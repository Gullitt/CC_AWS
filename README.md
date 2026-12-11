# Cosplay Costume Loan System

Individual project for AWS Cloud Computing (Track A, Cloud VM).
Author: M Dimas Dwi Ananda, NIM 24/536904/TK/59594

A cosplay community lends costumes to its members. This project is a small REST API and web page to record a loan, look it up, update it (for example, mark it as returned), and delete it. The app runs on Amazon EC2 and stores data in Amazon RDS for MySQL.

**Demo video:** https://youtu.be/GZjyh-ZrB2E

## Architecture (as built)

![Architecture](docs/architecture.png)

*The diagram shows the subnets in use. As built, the VPC also has a second public subnet (us-east-1b), which is currently unused.*

- **Region:** us-east-1 (N. Virginia)
- **VPC** `cosplay-loans-vpc` (10.0.0.0/16) with **2 public subnets** (us-east-1a, us-east-1b) and **2 private subnets** (us-east-1a, us-east-1b). EC2 runs in public subnet 1 (us-east-1a); public subnet 2 is unused, kept for a future second instance or load balancer
- **Internet Gateway** attached to the VPC; the public route table sends `0.0.0.0/0` to it
- **EC2** (Ubuntu 24.04, t3.micro) in the public subnet runs Flask + Gunicorn as a systemd service named `loans`
- **RDS for MySQL** (Single-AZ) in a DB subnet group made of the two private subnets, `Publicly accessible: No`
- **Secrets Manager** holds the DB credentials (`cosplay-loans/db`); EC2 reads it through its IAM instance profile (LabRole), so no password is stored in code or on disk

Request flow: User → Internet Gateway → EC2 (port 80) → RDS (port 3306, private).

## AWS services used

| Service | Purpose |
|---|---|
| Amazon VPC (subnets, IGW, route tables) | Network isolation: public app, private database |
| Amazon EC2 | Runs the Flask API and web page |
| Amazon RDS for MySQL | Stores loan records |
| AWS Secrets Manager | Stores DB credentials |
| AWS IAM (LabRole instance profile) | Lets EC2 read the secret without access keys |
| Security Groups | `cosplay-web-sg` (HTTP 80 from internet; SSH 22 only from the EC2 Instance Connect range `18.206.107.24/29`), `cosplay-db-sg` (3306 only from `cosplay-web-sg`) |

### Design trade-offs

- **EC2 vs Lambda:** EC2 is simple to run a normal Flask app and easy to debug; Lambda would cost less at idle but needs API Gateway and more setup.
- **RDS vs DynamoDB:** loan data is relational and fits SQL well; RDS also handles backups. DynamoDB would scale more but needs a different data model.
- **Single-AZ vs Multi-AZ:** Single-AZ RDS and a single EC2 keep Learner Lab cost low, but there is no automatic failover.

## API endpoints

| Method | Path | Description | Success code |
|---|---|---|---|
| GET | `/` | Web page (list, add, mark returned, delete, Run test) | 200 |
| GET | `/health` | Health check | 200 |
| GET | `/loans` | List all loans | 200 |
| POST | `/loans` | Create a loan | 201 |
| GET | `/loans/{id}` | Get one loan | 200 (404 if not found) |
| PUT | `/loans/{id}` | Update a loan (e.g. `status: RETURNED`) | 200 |
| DELETE | `/loans/{id}` | Delete a loan | 204 |

Invalid input (missing field, unknown size such as `XXXL`, bad date format, due date before loan date, unknown status, body that is not an object) returns **400**.

Example:

```bash
curl -X POST http://<EC2_PUBLIC_IP>/loans \
  -H "Content-Type: application/json" \
  -d '{"costumeName":"Raiden Shogun","characterName":"Ei","size":"M","borrowerName":"Tari","borrowerId":"B1","loanDate":"2026-12-01","dueDate":"2026-12-08"}'
```

## Deployment steps

1. **VPC:** create a VPC (10.0.0.0/16) with 2 public subnets and 2 private subnets across us-east-1a and us-east-1b. Attach an Internet Gateway and route `0.0.0.0/0` from the public subnets to it. The private subnets have no route to the internet.
2. **Security groups:**
   - `cosplay-web-sg`: inbound HTTP 80 from `0.0.0.0/0`, and SSH 22 only from `18.206.107.24/29` (EC2 Instance Connect range for us-east-1).
   - `cosplay-db-sg`: inbound MySQL 3306 only from `cosplay-web-sg`.
3. **RDS:** create a DB subnet group with the two private subnets, then an RDS for MySQL instance (Single-AZ, `Publicly accessible: No`, security group `cosplay-db-sg`).
4. **Secrets Manager:** create secret `cosplay-loans/db` with the DB host, port, username, password, and database name.
5. **EC2:** launch Ubuntu 24.04 in the public subnet with `cosplay-web-sg` and the LabRole instance profile.
6. **Install the app** (connect with EC2 Instance Connect). Dependencies come from Ubuntu packages:

   ```bash
   sudo apt update
   sudo apt install -y git python3-flask python3-pymysql python3-boto3 gunicorn
   git clone https://github.com/Gullitt/CC_AWS.git
   sudo mkdir -p /opt/loans
   sudo cp CC_AWS/app.py /opt/loans/
   ```

   `app.py` reads the DB settings from Secrets Manager (`cosplay-loans/db`, region `us-east-1`) through the instance's IAM role, so no credentials are written on the server.

7. **Run as a systemd service** so it restarts after a crash or reboot. Create `/etc/systemd/system/loans.service`:

   ```ini
   [Unit]
   Description=Cosplay Loans API
   After=network-online.target

   [Service]
   DynamicUser=yes
   AmbientCapabilities=CAP_NET_BIND_SERVICE
   WorkingDirectory=/opt/loans
   ExecStart=/usr/bin/gunicorn --bind 0.0.0.0:80 --workers 2 app:app
   Restart=always

   [Install]
   WantedBy=multi-user.target
   ```

   `DynamicUser=yes` runs the app as an unprivileged throwaway user; `CAP_NET_BIND_SERVICE` only lets it bind port 80.

   Then:

   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now loans
   curl http://localhost/health
   ```

8. Open `http://<EC2_PUBLIC_IP>/` in a browser.

## Testing

See [TESTING.md](TESTING.md). Screenshots are in [`docs/evidence/`](docs/evidence/).

Note: `git grep -i password` only finds the field name `cfg["password"]` in `app.py` (the key read from Secrets Manager), not an actual password value.

## Known limitations

- HTTP only (no HTTPS).
- No user authentication.
- The app uses the DB admin account instead of a least-privilege user.
- LabRole is broader than needed (Learner Lab does not allow custom IAM roles).
- Single EC2 and Single-AZ RDS: no automatic failover.

## Cleanup

1. Terminate the EC2 instance.
2. Delete the RDS instance (skip final snapshot), then its DB subnet group.
3. Delete the secret `cosplay-loans/db` in Secrets Manager.
4. Delete `cosplay-db-sg` and `cosplay-web-sg`, then the VPC (subnets, route tables, Internet Gateway).
5. Check EC2, RDS, and Elastic IPs to confirm no billed resources remain.
