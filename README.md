# CloudVault

A serverless and hybrid AWS file registry built in **AWS Academy Learner Lab (`us-east-1`)** across two phases: a manual **Console Build** (Part 1) and an automated **CloudFormation** deployment (Part 2) defined in [`project.yaml`](./project.yaml). Users upload files through a web interface that validates file types, stores approved files in Amazon S3, records metadata in MySQL, triggers email notifications, and logs/alarms on rejected uploads alongside a separate admin dashboard and daily summary emails.

> **Score:** 105% + Extra Credit on both Part 1 and Part 2 

> **Author:** Joanna Pham 

## Architecture Overview

1. **Upload & Validation:** A user selects a file on the web page and submits it through the web API.
2. **Allowlist Check:** Lambda validates the file type.
   - **Allowed:** Stores the object in Amazon S3, writes a registry record to MySQL, and emails the owner.
   - **Rejected:** Discards the file, records a rejection entry, and raises an alarm.
3. **Registry & Downloads:** The web UI lists registered files with download links.
4. **Admin & Reporting:** A separate admin server (using `LabInstanceProfile`) displays database contents, and a scheduled/daily email reports totals.

## Project Parts

- **Part 1 — Console Build (100 pts + Extra Credit):** Manual provisioning and wiring in `us-east-1` across S3, MySQL, API/Lambda functions (`LabRole`), notifications/alarms, and the admin server (`LabInstanceProfile`).
- **Part 2 — CloudFormation (100 pts + Extra Credit):** Automated deployment of the CloudVault stack via [`project.yaml`](./project.yaml) in `us-east-1`, reusing existing lab IAM roles (`LabRole` and `LabInstanceProfile`).

## AWS Services & Stack

- **Compute & IAM:** AWS Lambda (`LabRole`), EC2 Admin Server (`LabInstanceProfile`)
- **Storage & Database:** Amazon S3, Amazon RDS / MySQL
- **API & Delivery:** Web UI + Web API layer, email notifications, CloudWatch/alarming
- **IaC & Environment:** AWS CloudFormation (`project.yaml`), AWS Academy Learner Lab (`us-east-1`)

## Quick Deploy (Part 2)

```bash
aws cloudformation deploy \
  --template-file project.yaml \
  --stack-name cloudvault \
  --region us-east-1 \
  --capabilities CAPABILITY_JOANNAPHAM_IAM