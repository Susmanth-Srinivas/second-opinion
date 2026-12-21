#!/bin/sh
# Deletes everything on AWS that deploy.sh created, so it stops costing money.
# The demo database is deleted too. Run from the project root:
#   deploy/aws/destroy.sh
set -eu
REGION="${AWS_REGION:-us-east-2}"

aws cloudformation delete-stack --region "$REGION" --stack-name second-opinion
echo "Deleting. This takes about 10 minutes."
aws cloudformation wait stack-delete-complete --region "$REGION" --stack-name second-opinion

for NAME in PINECONE_API_KEY ANTHROPIC_API_KEY LANGSMITH_API_KEY; do
    aws ssm delete-parameter --region "$REGION" --name "/second-opinion/$NAME" || true
done
echo "Everything is deleted."
