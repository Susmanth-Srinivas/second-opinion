#!/bin/sh
# Copies the keys from .env into AWS Parameter Store, encrypted: the three
# keys for outside services, and the key that callers of our own API must send.
# The values are never printed. Run from the project root:
#   deploy/aws/put_secrets.sh
set -eu
REGION="${AWS_REGION:-us-east-2}"

for NAME in PINECONE_API_KEY ANTHROPIC_API_KEY LANGSMITH_API_KEY API_KEY; do
    VALUE=$(grep "^$NAME=" .env | cut -d= -f2-)
    if [ -z "$VALUE" ]; then
        echo "$NAME is empty in .env" >&2
        exit 1
    fi
    aws ssm put-parameter --region "$REGION" --name "/second-opinion/$NAME" \
        --type SecureString --value "$VALUE" --overwrite > /dev/null
    echo "stored /second-opinion/$NAME"
done
