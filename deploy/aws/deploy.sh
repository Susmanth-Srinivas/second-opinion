#!/bin/sh
# Creates or updates everything on AWS. Run from the project root:
#   deploy/aws/deploy.sh
# It needs Docker running, an AWS sign-in, and S3_BUCKET in .env.
# Run deploy/aws/put_secrets.sh once before the first deploy.
set -eu
REGION="${AWS_REGION:-us-east-2}"
STACK=second-opinion
BUCKET=$(grep '^S3_BUCKET=' .env | cut -d= -f2-)
COMMIT=$(git rev-parse --short HEAD)

# Use the account's default network and its public subnets.
VPC=$(aws ec2 describe-vpcs --region "$REGION" --filters Name=is-default,Values=true \
    --query 'Vpcs[0].VpcId' --output text)
SUBNETS=$(aws ec2 describe-subnets --region "$REGION" \
    --filters Name=vpc-id,Values="$VPC" Name=default-for-az,Values=true \
    --query 'Subnets[0:2].SubnetId' --output text | tr '\t' ',')
# AWS's list of the addresses CloudFront calls from. Only they may reach the load balancer.
CLOUDFRONT=$(aws ec2 describe-managed-prefix-lists --region "$REGION" \
    --filters Name=prefix-list-name,Values=com.amazonaws.global.cloudfront.origin-facing \
    --query 'PrefixLists[0].PrefixListId' --output text)

apply_stack() {
    # $1 = how many copies of the API should run
    aws cloudformation deploy --region "$REGION" --stack-name "$STACK" \
        --template-file deploy/aws/stack.yml --capabilities CAPABILITY_IAM \
        --no-fail-on-empty-changeset \
        --parameter-overrides VpcId="$VPC" SubnetIds="$SUBNETS" ModelBucket="$BUCKET" \
            CloudFrontPrefixList="$CLOUDFRONT" ImageTag=live DesiredCount="$1"
}

output() {
    aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
        --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}

# 1. The first time, create everything with no API running yet, because the
#    image store must exist before an image can be pushed to it.
if ! aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" > /dev/null 2>&1; then
    echo "Creating the stack. The database takes about 10 minutes."
    apply_stack 0
fi

# 2. Build the image for AWS's ARM processors and push it. It gets two tags:
#    the commit, to know what it was built from, and "live", which the API runs.
REPOSITORY=$(output RepositoryUri)
aws ecr get-login-password --region "$REGION" \
    | docker login --username AWS --password-stdin "${REPOSITORY%%/*}"
docker build --platform linux/arm64 -t "$REPOSITORY:$COMMIT" -t "$REPOSITORY:live" .
docker push "$REPOSITORY:$COMMIT"
docker push "$REPOSITORY:live"

# 3. Apply the setup, then start new containers so they pick up the new image.
apply_stack 1
aws ecs update-service --region "$REGION" --cluster second-opinion \
    --service second-opinion-api --force-new-deployment > /dev/null
aws ecs wait services-stable --region "$REGION" --cluster second-opinion \
    --services second-opinion-api
echo "Deployed $COMMIT to $(output Url)"
