# SheRide: Cloud-Native AWS Deployment Architecture

This document describes the cloud-native production deployment architecture for **SheRide**, detailing the exact AWS services utilized, why they are selected, security controls, and step-by-step provisioning instructions.

---

## 1. Cloud Architecture Blueprint

```mermaid
flowchart TD
    subgraph Client ["Client Layer"]
        App["SheRide Flutter Mobile & Web Client"]
    end

    subgraph AWSCloud ["AWS Cloud (eu-west-1 / ap-south-1)"]
        WAF["AWS WAF (Rate Limiting & Threat Shield)"]
        ALB["Application Load Balancer (HTTPS & WebSocket)"]
        
        subgraph VPC ["Custom Amazon VPC (10.0.0.0/16)"]
            subgraph PublicSubnets ["Public Subnets (Multi-AZ)"]
                NAT["NAT Gateways"]
            end

            subgraph PrivateSubnets ["Private App Subnets"]
                Fargate["AWS Fargate (SheRide FastAPI Container Tasks)"]
            end

            subgraph DataSubnets ["Isolated Storage & Data"]
                S3["Amazon S3 (Encrypted Private Documents)"]
                SecretsMgr["AWS Secrets Manager (Credentials & Keys)"]
                CloudWatch["Amazon CloudWatch (Logs & Metrics)"]
            end
        end
    end

    subgraph SupabaseDB ["Database & Realtime Layer"]
        PG["Supabase / RDS PostgreSQL (24 Tables + RLS)"]
        Edge["Supabase Edge Functions (Deno Runtime)"]
    end

    App -->|HTTPS / WSS| WAF
    WAF --> ALB
    ALB --> Fargate
    Fargate --> S3
    Fargate --> SecretsMgr
    Fargate --> CloudWatch
    Fargate <--> PG
    App <--> Edge
```

---

## 2. Exact AWS Services Used & Clear Purposes

| AWS Service | Architectural Purpose | Why Chosen Over Alternatives |
| :--- | :--- | :--- |
| **AWS Fargate (Amazon ECS)** | Serverless container execution for the SheRide FastAPI REST + WebSocket application. | Eliminates EC2 server management, auto-scales on CPU/memory load during peak commute hours, zero operational maintenance. |
| **AWS Application Load Balancer (ALB)** | Entry-point routing, SSL/TLS termination (ACM certificates), and native WebSocket connection support. | Essential for sustaining persistent real-time WebSocket channels (`/api/v1/rides/ws/{ride_id}`) with sticky routing. |
| **Amazon S3 (Encrypted Private Bucket)** | Secure storage of driver driving licenses, vehicle registration documents, and identity selfies. | AES-256 server-side encryption (`aws:kms`), bucket policies blocking all public access, and short-lived pre-signed URL downloads. |
| **Amazon CloudWatch** | Centralized application log aggregation, performance formula tracking ($T_{avg}$, sync rate $S$), and alarm dispatching for Trip Guardian high-risk events. | Direct integration with ECS container stdout/stderr; native metrics dashboard. |
| **AWS Secrets Manager** | Encrypted storage of `DATABASE_URL`, `SHERIDE_JWT_SECRET`, and payment gateway test credentials. | Avoids hardcoding secrets in Git repositories or environment variables; supports secret rotation. |
| **AWS WAF** | Web Application Firewall attached to the ALB for IP rate limiting and SQL injection protection. | Prevents denial-of-service attacks on ride booking endpoints. |

---

## 3. Storage Security & Document Access Policies

1. **Private S3 Bucket**: The bucket `sheride-private-documents-${stage}` is created with `BlockPublicAcls = true`, `BlockPublicPolicy = true`, `IgnorePublicAcls = true`, `RestrictPublicBuckets = true`.
2. **Access Control**: Client applications never read S3 directly. The FastAPI backend generates short-lived (15-minute) AWS SigV4 Pre-signed GET URLs accessible only to authenticated users who own the document or authorized administrators.

---

## 4. Step-by-Step Deployment Guide

### Prerequisites
- AWS CLI configured (`aws configure` with an active AWS account)
- Docker Desktop or Docker engine
- Terraform >= 1.5.0 (optional for IaC execution)

### Step 1: Build & Push Docker Image to Amazon ECR
```powershell
# 1. Authenticate Docker with Amazon ECR
aws ecr get-login-password --region ap-south-1 | docker login --username AWS --password-stdin <YOUR_AWS_ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com

# 2. Build the production Docker image
docker build -f aws/Dockerfile -t sheride-backend:latest .

# 3. Tag and push to ECR repository
docker tag sheride-backend:latest <YOUR_AWS_ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/sheride-backend:latest
docker push <YOUR_AWS_ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/sheride-backend:latest
```

### Step 2: Provision Infrastructure using Terraform
```powershell
cd aws/terraform
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

### Step 3: Run Database Migrations
Connect to the database instance and apply the migrations:
```powershell
psql -h <DB_ENDPOINT> -U postgres -d sheride_db -f supabase/migrations/001_initial_schema.sql
psql -h <DB_ENDPOINT> -U postgres -d sheride_db -f supabase/migrations/002_rls_and_realtime.sql
```

> **Deployment Note**: As specified in project requirements, this AWS configuration is provided in full readiness (IaC templates, Docker container, and architecture documentation) and will not be claimed as active cloud-deployed until verified with live AWS credentials.
