#!/usr/bin/env bash

set -e

# create baku etl bucket
until aws --endpoint-url=${AWS_S3_ADDR} --region=${AWS_S3_REGION} s3 ls; do
    >&2 echo "Localstack S3 is unavailable - sleeping"
    sleep 1
done

aws --endpoint-url=${AWS_S3_ADDR} --region=${AWS_S3_REGION} s3 mb s3://${AWS_S3_LOCAL_BUCKET} || echo "Local S3 bucket is already created ..."
echo "local ETL bucket ${AWS_S3_LOCAL_BUCKET} created"


# create stream
until aws --endpoint-url=${AWS_S3_ADDR} --region=${AWS_S3_REGION} kinesis list-streams; do
    >&2 echo "Localstack Kinesis is unavailable - sleeping"
    sleep 1
done

aws --endpoint-url=${AWS_S3_ADDR} --region=${AWS_S3_REGION} kinesis create-stream --stream-name ${KINESIS_STREAM_NAME} --shard-count 1 || echo "Stream is already created ..."
echo "Local Kinesis stream:  ${KINESIS_STREAM_NAME} created"
