#!/bin/sh
# Creates or updates everything on AWS. Run from the project root:
#   deploy/aws/deploy.sh
# It needs Docker running, an AWS sign-in, and S3_BUCKET in .env.
# To let only one computer open the address: ALLOWED_CIDR=1.2.3.4/32 deploy/aws/deploy.sh
set -eu
REGION="${AWS_REGION:-us-east-2}"
STACK=second-opinion
BUCKET=$(grep '^S3_BUCKET=' .env | cut -d= -f2-)
TAG=$(git rev-parse --short HEAD)
ALLOWED_CIDR="${ALLOWED_CIDR:-0.0.0.0/0}"

# Use the account's default network and its public subnets.
VPC=$(aws ec2 describe-vpcs --region "$REGION" --filters Name=is-default,Values=true \
    --query 'Vpcs[0].VpcId' --output text)
SUBNETS=$(aws ec2 describe-subnets --region "$REGION" \
    --filters Name=vpc-id,Values="$VPC" Name=default-for-az,Values=true \
    --query 'Subnets[0:2].SubnetId' --output text | tr '\t' ',')

apply_stack() {
    # $1 = image tag, $2 = how many copies of the API should run
    aws cloudformation deploy --region "$REGION" --stack-name "$STACK" \
        --template-file deploy/aws/stack.yml --capabilities CAPABILITY_IAM \
        --no-fail-on-empty-changeset \
        --parameter-overrides VpcId="$VPC" SubnetIds="$SUBNETS" ModelBucket="$BUCKET" \
            ImageTag="$1" DesiredCount="$2" AllowedCidr="$ALLOWED_CIDR"
}

output() {
    aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
        --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}

# 1. The first time, create everything with no API running yet, because the
#    image store must exist before an image can be pushed to it.
if ! aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" > /dev/null 2>&1; then
    echo "Creating the stack. The database takes about 10 minutes."
    apply_stack latest 0
fi

# 2. Build the image for AWS's ARM processors and push it.
REPOSITORY=$(output RepositoryUri)
aws ecr get-login-password --region "$REGION" \
    | docker login --username AWS --password-stdin "${REPOSITORY%%/*}"
docker build --platform linux/arm64 -t "$REPOSITORY:$TAG" .
docker push "$REPOSITORY:$TAG"

# 3. Start the API with that image.
apply_stack "$TAG" 1
echo "Deployed $TAG to $(output Url)"
