"""Lanza un SageMaker Training Job apuntando a los CSV de S3 (sin endpoints administrados)."""

from __future__ import annotations

import argparse
import time

import boto3


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", required=True, help="IAM role ARN para SageMaker")
    parser.add_argument("--image", required=True, help="URI de la imagen CPU de entrenamiento")
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--prefix", default="recsys")
    parser.add_argument("--job-name", default=f"recsys-hybrid-{int(time.time())}")
    parser.add_argument("--instance-type", default="ml.m5.large")
    parser.add_argument("--wait", action="store_true")
    args = parser.parse_args()

    prefix = args.prefix.rstrip("/")
    client = boto3.client("sagemaker")
    response = client.create_training_job(
        TrainingJobName=args.job_name,
        AlgorithmSpecification={
            "TrainingImage": args.image,
            "TrainingInputMode": "File",
        },
        RoleArn=args.role,
        InputDataConfig=[
            {
                "ChannelName": "train",
                "DataSource": {
                    "S3DataSource": {
                        "S3DataType": "S3Prefix",
                        "S3Uri": f"s3://{args.bucket}/{prefix}/data/train.csv",
                        "S3DataDistributionType": "FullyReplicated",
                    }
                },
                "ContentType": "text/csv",
            },
            {
                "ChannelName": "test",
                "DataSource": {
                    "S3DataSource": {
                        "S3DataType": "S3Prefix",
                        "S3Uri": f"s3://{args.bucket}/{prefix}/data/test.csv",
                        "S3DataDistributionType": "FullyReplicated",
                    }
                },
                "ContentType": "text/csv",
            },
        ],
        OutputDataConfig={"S3OutputPath": f"s3://{args.bucket}/{prefix}/output"},
        ResourceConfig={
            "InstanceType": args.instance_type,
            "InstanceCount": 1,
            "VolumeSizeInGB": 10,
        },
        StoppingCondition={"MaxRuntimeInSeconds": 3600},
    )
    print("training job:", response["TrainingJobArn"])

    if args.wait:
        waiter = client.get_waiter("training_job_completed_or_stopped")
        waiter.wait(TrainingJobName=args.job_name)
        desc = client.describe_training_job(TrainingJobName=args.job_name)
        print("estado:", desc["TrainingJobStatus"])
        print("artefacto:", desc.get("ModelArtifacts", {}).get("S3ModelArtifact"))


if __name__ == "__main__":
    main()
