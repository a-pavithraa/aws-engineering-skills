resource "random_password" "db" {
  length  = 32
  special = false
}

# Fails: the generated password is written to the state.
resource "aws_db_instance" "generated" {
  identifier          = "${var.name}-generated"
  engine              = "postgres"
  instance_class      = "db.t4g.micro"
  allocated_storage   = 20
  username            = "app"
  password            = random_password.db.result
  skip_final_snapshot = true
}

# Passes: RDS creates the password and keeps it in Secrets Manager.
resource "aws_db_instance" "managed" {
  identifier                  = "${var.name}-managed"
  engine                      = "postgres"
  instance_class              = "db.t4g.micro"
  allocated_storage           = 20
  username                    = "app"
  manage_master_user_password = true
  skip_final_snapshot         = true
}

# Passes: a write-only argument is never stored.
resource "aws_db_instance" "write_only" {
  identifier          = "${var.name}-write-only"
  engine              = "postgres"
  instance_class      = "db.t4g.micro"
  allocated_storage   = 20
  username            = "app"
  password_wo         = var.cluster_password
  password_wo_version = 1
  skip_final_snapshot = true
}

# Fails: a variable is still stored in the state once applied.
resource "aws_rds_cluster" "from_variable" {
  cluster_identifier  = "${var.name}-cluster"
  engine              = "aurora-postgresql"
  master_username     = "app"
  master_password     = var.cluster_password
  skip_final_snapshot = true
}

# Passes: RDS manages the cluster's password.
resource "aws_rds_cluster" "managed" {
  cluster_identifier          = "${var.name}-managed-cluster"
  engine                      = "aurora-postgresql"
  master_username             = "app"
  manage_master_user_password = true
  skip_final_snapshot         = true
}
