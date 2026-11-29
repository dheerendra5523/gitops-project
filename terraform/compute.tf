# Dynamically fetch latest Ubuntu 22.04 LTS AMI in ap-south-1
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"] # Canonical

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}

# Generate SSH Key Pair for Ansible
resource "tls_private_key" "k3s_key" {
  algorithm = "RSA"
  rsa_bits  = 4096
}

resource "aws_key_pair" "k3s_key_pair" {
  key_name   = "${var.project_name}-k3s-key"
  public_key = tls_private_key.k3s_key.public_key_openssh
}

resource "local_file" "private_key_pem" {
  content         = tls_private_key.k3s_key.private_key_pem
  filename        = "${path.module}/../ansible/k3s-key.pem"
  file_permission = "0400"
}

# Free-Tier EC2 Instance (t2.micro or t3.micro depending on account eligibility)
  resource "aws_instance" "k3s_server" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = "t3.small"
  subnet_id              = aws_subnet.public_1.id 
  key_name               = aws_key_pair.k3s_key_pair.key_name
  vpc_security_group_ids = [aws_security_group.k3s_sg.id] # Keep your existing SG reference

  # 1. Automatically update apt and install Ansible on first boot
  user_data = <<-EOF
    #!/bin/bash
    apt-get update -y
    apt-get install -y software-properties-common
    add-apt-repository --yes --update ppa:ansible/ansible
    apt-get install -y ansible
  EOF

  # SSH connection details for Terraform provisioners
    connection {
    type        = "ssh"
    user        = "ubuntu"
    private_key = tls_private_key.k3s_key.private_key_pem # Match your exact tls_private_key resource name
    host        = self.public_ip
  }


  # 2. Automatically copy ONLY the playbook (no inventory.ini needed)
  provisioner "file" {
    content     = templatefile("${path.module}/../ansible/setup-k3s-argocd.yml",{
    weather_api_url = aws_lambda_function_url.weather_api_url.function_url
    public_ip =  self.public_ip
    })
    destination = "/home/ubuntu/setup-k3s-argocd.yml"
  }

  # 3. Wait for cloud-init (Ansible install) to finish, then run the playbook
  provisioner "remote-exec" {
    inline = [
      "cloud-init status --wait",
      "ansible-playbook -i 'localhost,' -c local /home/ubuntu/setup-k3s-argocd.yml"
    ]
  }

  tags = {
    Name = "k3s-argocd-server"
  }



  root_block_device {
    volume_size = 20 # Free tier allows up to 30 GB EBS
    volume_type = "gp3"
  }
  }

