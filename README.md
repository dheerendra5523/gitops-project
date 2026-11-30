# End-to-End AWS Infrastructure & GitOps Pipeline

An automated cloud-native DevOps project demonstrating **Infrastructure as Code (Terraform)**, **Configuration Management (Ansible)**, **CI/CD (GitHub Actions)**, and **GitOps Continuous Delivery (Argo CD)** on **AWS** and **k3s**.

---

## Architecture Overview

```text
Developer Push (main)
        │
        ▼
┌───────────────────┐     Builds & Pushes Image     ┌───────────────────┐
│  GitHub Actions   │ ────────────────────────────► │    Docker Hub     │
│    (CI Pipeline)  │                               └───────────────────┘
└───────────────────┘                                         │
        │ Updates image SHA in k8s-manifests.yaml               │ Pulls Image
        ▼                                                     ▼
┌───────────────────┐     Watches & Auto-Syncs      ┌───────────────────┐
│ GitHub Repository │ ◄──────────────────────────── │      Argo CD      │
└───────────────────┘                               │  (k3s on AWS EC2) │
                                                    └───────────────────┘
                                                              │
                                                              ▼
                                                    ┌───────────────────┐
                                                    │ Live Weather App  │
                                                    │   (Port 30080)    │
                                                    └─────────┬─────────┘
                                                              │ POST (ConfigMap URL)
                                                              ▼
                                                    ┌───────────────────┐
                                                    │ AWS Lambda + KMS  │
                                                    │  DynamoDB (TTL)   │
                                                    └───────────────────┘
```

### Cloud & Serverless Stack (Provisioned via Terraform)
* **Networking:** Custom VPC with public/private subnets, Internet Gateway, and least-privilege Security Groups.
* **Compute & Kubernetes:** Ubuntu 22.04 LTS EC2 instance (`t3.small`) bootstrapped via Ansible with swap memory, Docker, lightweight Kubernetes (**k3s**), Helm, and **Argo CD**.
* **Dynamic Config Bridge:** Terraform renders the live Lambda Function URL into Ansible via `templatefile()`, creating a Kubernetes `ConfigMap` (`app-config`) mounted into pods via `envFrom`.
* **Serverless API & Storage:** AWS Lambda (Python 3.12) exposed via Lambda Function URL (with dual `InvokeFunctionUrl` + `InvokeFunction` permissions), backed by a **KMS-encrypted Amazon DynamoDB** table (`weather-app-weather-logs`) with a 30-day TTL (`expires_at`) and least-privilege IAM policies.

---

## Repository Structure

```text
gitops-project/
├── .github/
│   └── workflows/
│       └── deploy.yml              # CI pipeline: builds Docker image & updates K8s manifest
├── ansible/
│   └── setup-k3s-argocd.yml        # Installs Docker, k3s, Helm, Argo CD & app-config ConfigMap
├── argocd/
│   └── weather-app.yaml            # Declarative Argo CD Application manifest
├── terraform/
│   ├── compute.tf                  # EC2 instance, SSH key pair generation & Ansible provisioner
│   ├── outputs.tf                  # Outputs Argo CD URL, DynamoDB table name & EC2 public IP
│   ├── providers.tf                # AWS, TLS, Local & Random providers
│   ├── serverless.tf               # AWS Lambda, Function URL, permissions & least-privilege IAM
│   ├── storage_db.tf               # S3 bucket, Customer-Managed KMS key & DynamoDB table with TTL
│   ├── variables.tf                # Configurable project variables
│   ├── vpc.tf                      # Custom VPC, subnets, routing & security groups
│   └── lambda_src/
│       └── handler.py              # Serverless weather search logger function
├── weather-app/
│   ├── app.py                      # Python Flask app fetching live forecasts via Open-Meteo API
│   ├── Dockerfile                  # Production Gunicorn container image
│   ├── requirements.txt            # Python dependencies
│   └── k8s-manifests.yaml          # Kubernetes Deployment (ConfigMap envFrom) & NodePort Service
└── .gitignore                      # Excludes Terraform state, .pem keys, and build artifacts
```

---

## Prerequisites

* **AWS Account** & configured AWS CLI (`aws configure`)
* **Terraform** (`>= 1.5`)
* **Docker Hub Account** & Personal Access Token
* **GitHub Repository Secrets** configured under *Settings → Secrets and variables → Actions*:
  * `DOCKERHUB_USERNAME`
  * `DOCKERHUB_TOKEN`

---

## Deployment Guide

### 1. Provision AWS Infrastructure & Bootstrap k3s
```bash
cd terraform
terraform init
terraform apply --auto-approve
```
Terraform automatically:
1. Provisions the VPC, Security Groups, Customer-Managed KMS key, S3 bucket, DynamoDB table (`weather-app-weather-logs`), and Lambda Function URL.
2. Generates an RSA SSH key pair (`ansible/k3s-key.pem`) and launches an Ubuntu 22.04 EC2 instance.
3. Renders and runs `ansible/setup-k3s-argocd.yml` to install Docker, k3s, Helm, and Argo CD, create the `app-config` ConfigMap with the live Lambda URL, and print the Argo CD UI URL and initial admin password.

### 2. Deploy the Application via Argo CD
Apply the declarative Argo CD `Application` manifest on the cluster (or let Ansible apply it automatically):
```bash
ssh -i ansible/k3s-key.pem ubuntu@<EC2_PUBLIC_IP>
kubectl apply -f https://githubusercontent.com
```

### 3. Access the Live Application & Argo CD UI
* **Weather App UI:** `http://<EC2_PUBLIC_IP>:30080`
* **Argo CD Dashboard:** `https://<EC2_PUBLIC_IP>:30443` (Username: `admin`)

---

## End-to-End GitOps Workflow

1. Push a code update inside `weather-app/` to the `main` branch.
2. **GitHub Actions** builds a new Docker image tagged with `${{ github.sha }}`, pushes it to Docker Hub, and commits the updated image tag back to `weather-app/k8s-manifests.yaml` (`paths-ignore` prevents recursive CI loops).
3. **Argo CD** detects the manifest change in Git and performs an automated, self-healing rolling update on the k3s cluster.
4. Searching any city in the web UI triggers an outbound `POST` to the AWS Lambda Function URL, persisting search analytics into the KMS-encrypted DynamoDB table.

---

## Cleanup (Avoid AWS Charges)

To tear down all provisioned AWS resources when finished:
```bash
cd terraform
terraform destroy --auto-approve
```
