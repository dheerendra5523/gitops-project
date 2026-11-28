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
                                                    └───────────────────┘
```

### Cloud & Serverless Stack (Provisioned via Terraform)
* **Networking:** Custom VPC with public/private subnets, Internet Gateway, and least-privilege Security Groups.
* **Compute & Kubernetes:** Ubuntu 22.04 LTS EC2 instance (`t3.small`) bootstrapped via Ansible with Docker, lightweight Kubernetes (**k3s**), Helm, and **Argo CD**.
* **Serverless API:** AWS Lambda (Python 3.12) exposed via Lambda Function URL, backed by a **KMS-encrypted Amazon DynamoDB** table with least-privilege IAM policies.

---

## Repository Structure

```text
gitops-project/
├── .github/
│   └── workflows/
│       └── deploy.yml              # CI pipeline: builds Docker image & updates K8s manifest
├── ansible/
│   └── setup-k3s-argocd.yml        # Installs Docker, k3s, Helm, and Argo CD on EC2
├── terraform/
│   ├── compute.tf                  # EC2 instance, SSH key pair generation & Ansible provisioner
│   ├── serverless.tf               # AWS Lambda, DynamoDB, KMS encryption & least-privilege IAM
│   ├── vpc.tf                      # Custom VPC, subnets, routing & security groups
│   └── lambda_src/
│       └── handler.py              # Serverless order handler function
├── weather-app/
│   ├── app.py                      # Python Flask app fetching live forecasts via Open-Meteo API
│   ├── Dockerfile                  # Production Gunicorn container image
│   ├── requirements.txt            # Python dependencies
│   └── k8s-manifests.yaml          # Kubernetes Deployment & NodePort Service (30080)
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
1. Provisions the VPC, Security Groups, KMS key, DynamoDB table, and Lambda Function URL.
2. Generates an RSA SSH key pair (`ansible/k3s-key.pem`) and launches an Ubuntu 22.04 EC2 instance.
3. Runs `ansible/setup-k3s-argocd.yml` to install Docker, k3s, and Argo CD.

### 2. Retrieve Argo CD Initial Admin Password
SSH into the EC2 instance and decode the initial admin secret:
```bash
ssh -i ansible/k3s-key.pem ubuntu@<EC2_PUBLIC_IP>
sudo kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo
```

### 3. Deploy the Application via Argo CD
Apply the Argo CD `Application` manifest on the cluster:
```bash
cat <<EOF | sudo kubectl apply -f -
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: weather-app
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com
    targetRevision: main
    path: weather-app
  destination:
    server: https://default.svc
    namespace: default
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
EOF
```

### 4. Access the Live Application
Open the application in your browser via the EC2 public IP and NodePort:
```text
http://<EC2_PUBLIC_IP>:30080
```

---

## End-to-End GitOps Workflow

1. Push a code update inside `weather-app/` to the `main` branch.
2. **GitHub Actions** builds a new Docker image tagged with `${{ github.sha }}`, pushes it to Docker Hub, and commits the updated image tag back to `weather-app/k8s-manifests.yaml`.
3. **Argo CD** detects the manifest change in Git and performs a zero-downtime rolling update on the k3s cluster.

---

## Cleanup (Avoid AWS Charges)

To tear down all provisioned AWS resources when finished:
```bash
cd terraform
terraform destroy --auto-approve
```
