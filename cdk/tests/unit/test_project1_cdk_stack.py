import aws_cdk as cdk
from aws_cdk import assertions

from project1_cdk.project1_cdk_stack import Project1CdkStack


def make_template():
    # Dummy account/region: tests build the template locally, no AWS calls.
    app = cdk.App()
    stack = Project1CdkStack(
        app,
        "TestStack",
        env=cdk.Environment(account="123456789012", region="eu-west-2"),
    )
    return assertions.Template.from_stack(stack)


def test_resource_counts():
    template = make_template()
    template.resource_count_is("AWS::IAM::User", 10)
    template.resource_count_is("AWS::IAM::Group", 4)
    template.resource_count_is("AWS::IAM::ManagedPolicy", 3)
    template.resource_count_is("AWS::S3::Bucket", 2)


def test_mfa_policy_denies_without_mfa():
    template = make_template()
    template.has_resource_properties(
        "AWS::IAM::ManagedPolicy",
        {
            "ManagedPolicyName": "cdk-Enforce-MFA",
            "PolicyDocument": {
                "Statement": assertions.Match.array_with(
                    [
                        assertions.Match.object_like(
                            {
                                "Sid": "DenyAllExceptListedIfNoMFA",
                                "Effect": "Deny",
                                "Condition": {
                                    "BoolIfExists": {
                                        "aws:MultiFactorAuthPresent": "false"
                                    }
                                },
                            }
                        )
                    ]
                )
            },
        },
    )


def test_buckets_block_public_access():
    template = make_template()
    template.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True,
                "BlockPublicPolicy": True,
                "IgnorePublicAcls": True,
                "RestrictPublicBuckets": True,
            }
        },
    )
