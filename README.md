# StartupCo – AWS IAM Security

> **Cloud Engineering Academy – Project 1.** A course project based on a fictional company. I played the role of a consultant brought in to secure a start-up's AWS account. All work was done in my own AWS sandbox account (Region: **eu-west-2, London**).

I secured StartupCo's AWS account by stopping the shared use of root, creating individual IAM users in role-based groups with least-privilege permissions, enforcing MFA and a strong password policy, and testing it all as a real user. As a bonus, I rebuilt the whole setup three times with infrastructure as code (**CloudFormation, Terraform and AWS CDK in Python**) and compared the tools.

---

## Contents

1. [The problem](#the-problem)
2. [Current architecture](#current-architecture)
3. [Solution overview](#solution-overview)
4. [Securing the root account](#1-securing-the-root-account)
5. [Users and groups](#2-users-and-groups)
6. [Permissions by group](#3-permissions-by-group)
7. [Security requirements](#4-security-requirements)
8. [Testing](#5-testing)
9. [Bonus: infrastructure as code](#6-bonus-infrastructure-as-code)
10. [Challenges and lessons learned](#7-challenges-and-lessons-learned)
11. [Future improvements](#8-future-improvements)
12. [Repository structure](#repository-structure)

---

## The problem

StartupCo's 10 employees all shared the AWS root account credentials to access and manage their cloud resources, and those credentials were passed around in the team chat. The root account has full, unrestricted control of everything in the AWS account, so this created serious risks for the business:

- **No accountability.** Because everyone used the same login, there was no way to tell who did what. If something was changed, deleted or misused, it would all show as "root", and nobody could tell which person was responsible.
- **No separate permissions.** Every team had the same full access, whether they needed it or not. A finance employee could delete servers just as easily as an engineer could.
- **No MFA.** The password was the only thing protecting the account. With MFA, an attacker who gets the password still needs the code from the user's own MFA device, which is much harder to get.
- **No password policy.** There were no rules on length or complexity, so weak, easy-to-guess passwords were allowed. Attackers, including automated tools and AI agents, can crack those quickly.
- **Credentials shared in team chat.** The root password sat in the chat history. Anyone who got access to the chat, or to one employee's chat account, would have full control of AWS.
- **No way to remove a leaver.** Because everyone used the same password, you couldn't take away one person's access when they left the company. The only option was to change the password and share the new one with everyone, and until that happened, the person who left still had full control of the account.

As a fitness app, StartupCo holds customers' personal data. If an attacker got into the root account, they could view, steal or delete that data. That would be a data breach under UK GDPR, which brings legal consequences, and it would seriously damage StartupCo's **reputation**. Customers would stop trusting the company with their data.

## Current architecture

![StartupCo current state: 10 employees sharing root credentials](screenshots/01-architecture/01-architecture-current-state.png)

*Network layout is illustrative; the brief did not specify the existing subnet configuration.*

## Solution overview

| Area | What I did |
|---|---|
| Root account | MFA turned on, no access keys, no longer used for daily work |
| People | One IAM user per employee, each in a role-based group |
| Permissions | Least privilege per group, using AWS managed policies plus custom S3 policies |
| MFA | Custom **Enforce-MFA** policy on every group blocks almost everything until the user signs in with MFA |
| Passwords | Account password policy: 12+ characters, all four character types, no reuse of the last 5 |
| Bonus | The same setup rebuilt with CloudFormation, Terraform and CDK, each tested and torn down |

---

## 1. Securing the root account

- **MFA on the root account.** I turned on MFA for root. Now, after entering the password, you also have to enter a code from the MFA device before you can sign in. If someone steals the password, it isn't enough on its own.
- **Stopped using root for daily work.** I created my own IAM user, **Solomon_Admin**, and use that day to day instead of root. Root is now only for the few tasks that genuinely need it. Unlike root, an IAM user can be given limited permissions, shows up by name in the logs, and can be disabled or deleted if needed.
- **Root credentials stored securely.** The root password is kept in my browser's password manager, not written down or shared in chat. Root's MFA is set up on Google Authenticator on my phone, so signing in as root needs both the saved password and my phone.

Root has a virtual MFA device and **no access keys**, which is what AWS recommends:

![Root user with MFA enabled and no access keys](screenshots/02-root-account/02-root-mfa-enabled-no-access-keys.png)

## 2. Users and groups

I set up the users and groups in the IAM (Identity and Access Management) console. I created one IAM user for each employee, with console access, and created four groups based on job role. Each user was then added to the right group:

| Group | Users | Count |
|---|---|---|
| Developers | Dev-1 to Dev-4 | 4 |
| Operations | Ops-1, Ops-2 | 2 |
| Finance | Finance-1 | 1 |
| Analysts | Analyst-1 to Analyst-3 | 3 |

**Why groups instead of giving permissions to each user directly:**

- **Consistency.** Permissions are attached once to the group, and every user in it gets exactly the same access. There's no risk of one developer ending up with different permissions from another.
- **Fewer mistakes.** Once users are in the right group, you can't accidentally give a Finance user the Developers' permissions, because you're managing four groups instead of ten individual users.
- **Easier changes.** When someone joins, leaves or changes role, you just add them to a group, remove them, or move them between groups. You don't have to rebuild their permissions from scratch.

*Each user also has the AWS-managed IAMUserChangePassword policy, added automatically by the forced password reset on first sign-in.*

## 3. Permissions by group

Every group has the **Enforce-MFA** policy (see [Security requirements](#4-security-requirements)), which blocks almost everything until the user has signed in with MFA. A stolen or guessed password isn't enough on its own.

### Developers

| Policy | What it allows | Why |
|---|---|---|
| AmazonEC2FullAccess (AWS managed) | Launch, manage and stop EC2 servers | Developers build and run the app's servers |
| CloudWatchLogsReadOnlyAccess (AWS managed) | View application logs | To debug problems, without being able to change or delete logs |
| Developers-S3-AppAssets (custom) | Read, upload and delete files in the **app-assets** bucket only | Developers manage the application's files |
| Enforce-MFA (custom) | Blocks almost everything until the user has signed in with MFA | Stops a stolen password being enough on its own |

This follows **least privilege**: Developers get what their job needs and nothing else. They can't see the **user-data** bucket, because customer data isn't part of their role. They can't change logs, so the record of what happened stays trustworthy. They have no access to Operations' databases or Finance's billing, because that isn't their job.

![Developers group permissions](screenshots/04-permissions-and-password-policy/04-developers-permissions.png)

### Operations

| Policy | What it allows | Why |
|---|---|---|
| AmazonEC2FullAccess (AWS managed) | Launch, manage and stop EC2 servers | Operations keeps the servers running |
| CloudWatchFullAccessV2 (AWS managed) | Full control of logs, metrics, alarms and dashboards | To monitor the whole system and set up alerts when something breaks |
| AmazonSSMFullAccess (AWS managed) | Systems Manager: patch servers and run commands across them | To manage servers centrally instead of logging in to each one |
| AmazonRDSFullAccess (AWS managed) | Create, manage and back up RDS databases | Operations looks after StartupCo's database |
| Enforce-MFA (custom) | Blocks almost everything until the user signs in with MFA | A stolen or guessed password isn't enough on its own |

**Why Operations gets full CloudWatch but Developers only get read-only logs:** Operations is responsible for keeping everything running. They need to create and change alarms, dashboards and log settings so problems are caught quickly. Developers only need to *read* logs to debug their code. Creating or deleting monitoring isn't part of their job, so they don't get it.

**Why Systems Manager:** it lets Operations patch servers and run commands on many servers at once, without logging in to each one individually. That saves time, keeps servers consistent, and reduces the chance of mistakes from doing things by hand.

### Finance

| Policy | What it allows | Why |
|---|---|---|
| Billing (AWS job-function) | View bills, usage and Cost Explorer, and manage budgets | Finance tracks what StartupCo is spending and sets budgets |
| ViewOnlyAccess (AWS job-function) | See what resources exist, without changing them or opening their contents | So Finance can match costs to the resources behind them |
| Enforce-MFA (custom) | Blocks almost everything until the user signs in with MFA | A stolen or guessed password isn't enough on its own |

Finance's job is to review costs, not to run the infrastructure. They need to *see* what's running so they can spot where money is going and recommend scaling things up or down, but they don't need to change it themselves.

**Why ViewOnlyAccess and not ReadOnlyAccess:** ReadOnlyAccess would let Finance open and read the **contents** of files in S3, including customer data in the user-data bucket. Finance doesn't need customer data to do their job, so giving them that access would be an unnecessary privacy risk. ViewOnlyAccess shows them what resources exist without letting them read what's inside.

### Analysts

| Policy | What it allows | Why |
|---|---|---|
| AmazonRDSReadOnlyAccess (AWS managed) | View information about the databases (settings, status, snapshots) | So Analysts can see what databases exist and their details |
| Analysts-S3-UserData-ReadOnly (custom) | List and read files in the **user-data** bucket only. No uploading or deleting | Analysts analyse the fitness app's customer data |
| Enforce-MFA (custom) | Blocks almost everything until the user signs in with MFA | A stolen or guessed password isn't enough on its own |

**Why Analysts can read the user-data bucket but Developers can't:** analysing customer data is the Analysts' whole job, so they need to read it. It isn't part of a developer's job, so Developers are blocked. Analysts get **read-only** access, so they can't change or delete customer data, by accident or otherwise.

**What RDS read-only through IAM actually covers:** IAM controls the **AWS side** of RDS, meaning information about the database such as its settings and status. It doesn't give access to the data **inside** the database. That's controlled separately, by the database's own user accounts and permissions. To query the data, Analysts would also need a **read-only database user** created inside the database itself.

## 4. Security requirements

### Enforce-MFA policy (custom)

Every group has the Enforce-MFA policy attached. It works in two parts:

- **What users can do before MFA:** set up their own MFA device, change their own password and see the password rules. That's all they need to get themselves set up on first sign-in.
- **A Deny on everything else:** until the user has signed in with MFA, every other action is blocked. In AWS, a **Deny always overrides an Allow**, so even the permissions from their group don't work until MFA is done.

Once a user signs in with their password **and** the code from their own MFA device (for example, an authenticator app on their phone), the Deny no longer applies and they get the permissions their group gives them.

The policy is based on AWS's own example for letting users manage their own MFA. I made one deliberate change: users can **change their password before setting up MFA**. That's needed because new users are forced to set a new password on first sign-in. Without the change, they'd be stuck: unable to change their password without MFA, and unable to set up MFA without first changing their password.

### Password policy (account-wide)

| Setting | Choice |
|---|---|
| Minimum length | 12 characters |
| Character types | At least one uppercase, lowercase, number and symbol |
| Users can change their own password | Yes |
| Prevent reuse | Last 5 passwords |
| Expiry | Never |

**Why no expiry:** I followed NCSC (National Cyber Security Centre) guidance. Forcing people to change passwords regularly tends to make them choose weaker, predictable ones (for example, adding 1 to the end each time). It's better to have a strong password from the start and change it only if there's a sign it's been compromised. MFA adds the extra protection on top.

![Account password policy](screenshots/04-permissions-and-password-policy/04-password-policy-summary.png)

## 5. Testing

I tested the setup by signing in as **Dev-1**, one of the Developers, in a private browser window and checking four things:

| Test | Expected | Result |
|---|---|---|
| Open S3 **before** MFA is set up | Blocked | ✅ "You don't have permissions to list buckets" |
| Set up MFA, then sign in again with the MFA code | Bucket list loads | ✅ Buckets listed |
| Open the **app-assets** bucket | Allowed (Developers manage app files) | ✅ Opened, with Upload available |
| Open the **user-data** bucket | Denied (customer data isn't a developer's job) | ✅ "Insufficient permissions to list objects" |

| Before MFA: blocked | After MFA: bucket list loads |
|---|---|
| ![Before MFA](screenshots/05-console-testing/05-test-dev1-before-mfa-s3-denied.png) | ![After MFA](screenshots/05-console-testing/05-test-dev1-after-mfa-s3-bucket-list.png) |
| **App-assets: allowed** | **User-data: denied** |
| ![App-assets allowed](screenshots/05-console-testing/05-test-dev1-app-assets-bucket-allowed.png) | ![User-data denied](screenshots/05-console-testing/05-test-dev1-user-data-bucket-denied.png) |

Together, these prove that the **Enforce-MFA** policy blocks access until MFA is used, that the **Developers group** gets its permissions after MFA, and that **least privilege** works: Developers can reach the bucket they need and are blocked from the one they don't.

I ran the same test **four times**: once each for the console setup, CloudFormation, Terraform and CDK (as `Dev-1`, `cfn-Dev-1`, `tf-Dev-1` and `cdk-Dev-1`). All four gave the same results. The CDK version also has **automated unit tests** that check, before anything is deployed, that the template has 10 users, 4 groups, 3 policies and 2 buckets, that the MFA Deny statement is there, and that both buckets block public access.

![CDK unit tests passing](screenshots/08-cdk/08-cdk-tests-passed.png)

## 6. Bonus: infrastructure as code

As a bonus, I rebuilt the whole setup three times with infrastructure as code, so I could compare the tools. Each version uses a prefix (`cfn-`, `tf-`, `cdk-`) so it could run alongside the console setup without clashing.

| | CloudFormation | Terraform | CDK (Python) |
|---|---|---|---|
| Written in | YAML template | HCL | Python |
| Who tracks what's deployed | AWS (the stack) | Terraform's own state file | AWS (it deploys through CloudFormation) |
| Deleting a user who still had MFA | ❌ Failed, fixed by hand | ✅ Worked, because I set `force_destroy` | ❌ Failed (same as CloudFormation) |
| What stood out | Simple, but repetitive to write | Clear plan/apply workflow and a clean teardown | Loops and unit tests, but extra setup (bootstrapping) |

**Which I'd choose for StartupCo: Terraform.** It was the most straightforward to work with. `terraform plan` showed exactly what would change before anything happened, and `terraform destroy` removed everything in one go, including the test user who still had MFA. With CloudFormation and CDK, I had to remove that user's MFA by hand before the delete would finish.

CDK had real strengths too: writing the users as a loop in Python, and unit tests that checked the setup before deploying. For a team that's already strong in Python or TypeScript, it would be a good choice.

I also caught a problem with CDK before it caused damage: `cdk diff` showed it was about to deploy to **us-east-1 (N. Virginia)** instead of **eu-west-2 (London)**, because it took the Region from my AWS CLI profile. I fixed it by setting the Region in the code, so it can't happen again.

| CloudFormation: delete failed (user still had MFA) | Terraform: clean destroy |
|---|---|
| ![CloudFormation delete failed](screenshots/06-cloudformation/06-cfn-stack-delete-failed.png) | ![Terraform destroy complete](screenshots/07-terraform/07-tf-destroy-complete.png) |

![CDK diff showing the wrong Region before deploying](screenshots/08-cdk/08-cdk-diff-wrong-region-us-east-1.png)

**Not managed in code:** the account password policy stays in the console for all three versions. CloudFormation (and so CDK) has no resource for it, and in Terraform I removed it from state before destroying so the teardown wouldn't delete the account's real policy. Console passwords are also not stored in code.

<details>
<summary><strong>How to run each version</strong></summary>

**CloudFormation**
```bash
aws cloudformation deploy \
  --template-file cloudformation/startupco-iam-cfn.yaml \
  --stack-name startupco-iam-cfn \
  --parameter-overrides Prefix=cfn \
  --capabilities CAPABILITY_NAMED_IAM \
  --region eu-west-2 --profile <your-profile>
```

**Terraform**
```bash
cd terraform
terraform init
terraform plan
terraform apply
# before destroying, stop Terraform managing the account password policy:
terraform state rm aws_iam_account_password_policy.this
terraform destroy
```

**CDK (Python)**
```bash
cd cdk
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
cdk bootstrap --profile <your-profile>
cdk diff --profile <your-profile>
cdk deploy --profile <your-profile>
cdk destroy --profile <your-profile>
```
</details>

## 7. Challenges and lessons learned

| Challenge | What happened | What I learned |
|---|---|---|
| **CloudFormation delete failed** | The stack couldn't delete `cfn-Dev-1` because the user still had an MFA device. I had to remove it by hand, then delete again. | IAM won't delete a user who still has MFA or a console password. CloudFormation and CDK don't clean these up for you, but Terraform can, with `force_destroy`. |
| **Getting the MFA policy right** | New users were forced to change their password on first sign-in, but the MFA policy blocked that until MFA was set up, so they were stuck. | Test policies as a real user, not just as an admin, and understand *why* AWS's examples are written the way they are before changing them. |
| **Root user vs account name** | I mixed up the root user with **Admin_Dsoli11**, which is actually the **account name** shown in the console, not a user. | Check who you're signed in as (root or an IAM user) before making changes, and give accounts and users clearly different names. |
| **Python too old for CDK** | The current CDK library needs Python 3.10+, but my Mac had 3.9. I installed Python 3.14, installed its SSL certificates, and later rebuilt the virtual environment after renaming a folder that had a trailing space. | Check what version a tool actually requires, and use the newest version **it supports**, not just the newest one available. A virtual environment can't be moved: if its folder changes, rebuild it. |
| **CDK targeting the wrong Region** | `cdk diff` showed the stack was about to deploy to N. Virginia instead of London, because CDK took the Region from my CLI profile. I set the Region in the code before deploying. | Always read the diff before deploying, and set the Region explicitly instead of letting the tool decide. |
| **"Leftover" IAM policies** | After `cdk destroy`, two policies still seemed to exist. After a refresh, they were gone. It was a stale console page. | Refresh and double-check before treating something as a real problem or deleting things by hand. |

## 8. Future improvements

- **Use IAM Identity Center for people.** Even admins should sign in through IAM Identity Center with temporary credentials, instead of long-term IAM users like Solomon_Admin.
- **Use a dedicated password manager for the root password.** For a real company, the root credentials would go in a dedicated, shared company vault (for example 1Password or Bitwarden), with access limited to one or two named people.
- **Register a backup MFA device for root.** If the phone is lost, root is locked out. AWS allows more than one MFA device per user, so a second device or hardware key kept somewhere safe removes that single point of failure.
- **Tighten Developers' EC2 access.** AmazonEC2FullAccess is broader than strictly needed (it also covers load balancing, auto scaling and CloudWatch alarms). A tighter version would be a custom policy limited to EC2, ideally restricted to instances tagged for the development environment.
- **Protect logs from deletion.** Operations' policies are broad: for example, they can delete log groups and databases. In a larger company, logs would be sent to a separate, locked-down account so nobody, including Operations, could delete the audit trail.
- **Narrow Finance's billing access.** The AWS Billing job-function policy also lets Finance change payment methods and make payments. A tighter setup would use a custom policy that allows viewing costs and managing budgets, but not changing payment details.
- **Give Analysts a read-only database user.** Create a read-only database user (or use RDS IAM database authentication) so Analysts can query the data without being able to change it. This project only covers the IAM side.
- **Store Terraform state remotely.** For a real team, Terraform's state file should be stored remotely (for example in an S3 bucket with locking), not on one person's laptop, so several people can work safely and the state isn't lost.
- **Restrict the CDK deployment role.** By default, the role CloudFormation uses to deploy CDK stacks has AdministratorAccess. In a real company, I'd restrict it with `--cloudformation-execution-policies`.

---

## Repository structure

```
startupco-aws-iam-security/
├── README.md
├── cloudformation/
│   └── startupco-iam-cfn.yaml
├── terraform/
│   ├── versions.tf
│   ├── variables.tf
│   ├── main.tf
│   ├── outputs.tf
│   └── .terraform.lock.hcl
├── cdk/
│   ├── app.py
│   ├── cdk.json
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── project1_cdk/
│   │   └── project1_cdk_stack.py
│   └── tests/unit/
│       └── test_project1_cdk_stack.py
└── screenshots/
    ├── 01-architecture/
    ├── 02-root-account/
    ├── 03-users-and-groups/
    ├── 04-permissions-and-password-policy/
    ├── 05-console-testing/
    ├── 06-cloudformation/
    ├── 07-terraform/
    └── 08-cdk/
```

**Full evidence:** every step is in the [`screenshots`](screenshots/) folder, numbered in the order I did it. Personal details (email address, passwords, access key IDs) have been blacked out.
