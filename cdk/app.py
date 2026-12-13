#!/usr/bin/env python3
import os

import aws_cdk as cdk

from project1_cdk.project1_cdk_stack import Project1CdkStack


app = cdk.App()

# Account comes from the AWS CLI profile used to run cdk
# (e.g. --profile Solomon_Admin), so no account ID is hard-coded in the repo.
# Region is pinned so the stack can never deploy to the profile's default Region.
Project1CdkStack(
    app,
    "Project1CdkStack",
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region="eu-west-2",
    ),
)

app.synth()
