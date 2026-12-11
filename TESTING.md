# Testing Evidence

All tests were run on 11 December 2026 against the deployed app on EC2 (public IP, port 80). Terminal tests were run from an EC2 Instance Connect session. Screenshots are in [`docs/evidence/`](docs/evidence/). In every screenshot the command and its output are visible, and no password or key is shown.

```bash
export HOST=http://<EC2_PUBLIC_IP>
```

Result column: ✅ = passed as expected.

## 1. API functionality

| # | Test | Command | Expected | Result | Evidence |
|---|---|---|---|---|---|
| 1.1 | Create | `curl -i -X POST $HOST/loans -H "Content-Type: application/json" -d '{"costumeName":"Armor Set","characterName":"Test Knight","size":"M","borrowerName":"Test User","borrowerId":"B001","loanDate":"2026-12-01","dueDate":"2026-12-08"}'` | 201, body has `loanId`, status BORROWED | ✅ | [1-1-create.png](docs/evidence/1-1-create.png) |
| 1.2 | Read | `curl -i $HOST/loans/<loanId>` | 200 and the same loan | ✅ | [1-2-read.png](docs/evidence/1-2-read.png) |
| 1.3 | List | `curl -i $HOST/loans` | 200, list contains the loan | ✅ | [1-3-list.png](docs/evidence/1-3-list.png) |
| 1.4 | Update | `curl -i -X PUT $HOST/loans/<loanId> -H "Content-Type: application/json" -d '{"status":"RETURNED"}'` | 200, status RETURNED | ✅ | [1-4-update.png](docs/evidence/1-4-update.png) |
| 1.5 | Delete | `curl -i -X DELETE $HOST/loans/<loanId>` | 204, no body | ✅ | [1-5-delete.png](docs/evidence/1-5-delete.png) |
| 1.6 | Read deleted | `curl -i $HOST/loans/<loanId>` | 404 | ✅ | [1-6-notfound.png](docs/evidence/1-6-notfound.png) |
| 1.7 | Web page | Open `$HOST/`, add and list a loan | Form works, list shows the loan | ✅ | [1-7-web.png](docs/evidence/1-7-web.png) |
| 1.8 | Run test button | Click **Run test** on `$HOST/` (calls `/health`, create, read, update, delete, final read) | All steps return the expected status codes | ✅ | [1-8-run-test.png](docs/evidence/1-8-run-test.png) |

## 2. Input validation

Errors have the form `{"error": "..."}`. All cases were run in one terminal session.

| # | Test | Payload change | Expected | Result |
|---|---|---|---|---|
| 2.1 | Missing required field | omit `borrowerName` | 400 `'borrowerName' is required` | ✅ |
| 2.2 | Invalid size | `"size":"XXXL"` | 400 `size must be one of XS, S, M, L, XL, XXL` | ✅ |
| 2.3 | Due date before loan date | `"dueDate":"2026-11-01"` | 400 `dueDate cannot be before loanDate` | ✅ |
| 2.4 | Bad date format | `"loanDate":"01-12-2026"` | 400 `dates must use YYYY-MM-DD` | ✅ |
| 2.5 | Invalid status | `"status":"LOST"` | 400 `status must be BORROWED or RETURNED` | ✅ |
| 2.6 | Body is not a JSON object | `-d '[1,2]'` | 400 `body must be a JSON object` | ✅ |
| 2.7 | Unknown id on read, update and delete | random UUID | 404 `loan not found` | ✅ |
| 2.8 | Empty update body | `PUT` with `{}` | 400 | ✅ |

Evidence: [2-validation.png](docs/evidence/2-validation.png)

## 3. Data persistence

1. Create a loan and note its `loanId`.
2. Check the row in RDS from the EC2 instance with a small Python script that reads the DB credentials from Secrets Manager (no password typed or shown) and runs `SELECT loanId, costumeName, status FROM loans WHERE loanId = <loanId>`.
3. Restart the app: `sudo systemctl restart loans`.
4. Call `GET /loans/<loanId>` again. The loan is still there.

| Step | Result | Evidence |
|---|---|---|
| Row exists in RDS | ✅ | [3-1-db-row.png](docs/evidence/3-1-db-row.png) |
| Loan still present after restart | ✅ | [3-2-after-restart.png](docs/evidence/3-2-after-restart.png) |

## 4. Security tests

| # | Test | How | Expected | Result | Evidence |
|---|---|---|---|---|---|
| 4.1 | Database not reachable from the internet | `getent hosts <RDS_ENDPOINT>` and `describe_db_instances` (boto3) | Endpoint resolves only to a private VPC address (10.0.x.x); `PubliclyAccessible: False`; DB subnets are the two private subnets | ✅ | [4-1-rds-private-ip.png](docs/evidence/4-1-rds-private-ip.png) |
| 4.2 | RDS public access is off | Console, RDS, Connectivity & security | "Internet access gateway: Disabled" (no public access) | ✅ | [4-2-rds-private.png](docs/evidence/4-2-rds-private.png) |
| 4.3 | Security group rules | Console, EC2, Security groups | `cosplay-web-sg`: 80 from anywhere, 22 only from EC2 Instance Connect range `18.206.107.24/29`; `cosplay-db-sg`: 3306 from `cosplay-web-sg` only | ✅ | [4-3-web-sg.png](docs/evidence/4-3-web-sg.png), [4-3-db-sg.png](docs/evidence/4-3-db-sg.png) |
| 4.4 | SSH not open to the internet | Console: inbound rules of `cosplay-web-sg` | Port 22 source is only `18.206.107.24/29` (AWS EC2 Instance Connect range for us-east-1), not `0.0.0.0/0` | ✅ | [4-3-web-sg.png](docs/evidence/4-3-web-sg.png) |
| 4.5 | SQL injection | `curl -i "$HOST/loans/1%27%20OR%20%271%27=%271"` and a POST with `"costumeName":"x'); DROP TABLE loans;--"`, then list again | 404 / stored as plain text; table intact | ✅ | [4-5-sql-injection.png](docs/evidence/4-5-sql-injection.png) |
| 4.6 | No credentials in the repo | `git grep -iE "password|secret|AKIA"` and `git log -p | grep -iE "password|AKIA"` | Nothing sensitive | ✅ | [4-6-git-grep.png](docs/evidence/4-6-git-grep.png) |
| 4.7 | Credentials come from Secrets Manager | Console: secret `cosplay-loans/db` exists (value not opened); EC2 instance profile = LabRole | Present | ✅ | [4-7-secrets.png](docs/evidence/4-7-secrets.png), [4-7-iam-role.png](docs/evidence/4-7-iam-role.png) |

Note on 4.6: the scan was run on a fresh clone of the repo (docs excluded, since they mention these words). The matches are only names, not values. `password` appears as the field name `cfg["password"]` in `app.py` (read from Secrets Manager at runtime), and `secret` appears in names such as the secret ID and Secrets Manager client. No `AKIA` access key was found.

## 5. Failure and recovery

| # | Scenario | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|
| 5.1 | App process crash | `sudo systemctl stop loans`, call the API (fails), `sudo systemctl start loans`, call again | API returns, old data still present | ✅ | [5-1-service-recovery.png](docs/evidence/5-1-service-recovery.png) |
| 5.2 | EC2 reboot | Reboot the instance from the console, wait, then check uptime, service state and data | Service starts automatically (`enabled`), data intact | ✅ | [5-2a-reboot-console.png](docs/evidence/5-2a-reboot-console.png), [5-2b-after-reboot.png](docs/evidence/5-2b-after-reboot.png) |

## Not covered

- No HTTPS (HTTP only).
- No user authentication.
- The app uses the DB admin account, not a least-privilege user.
- Single EC2 and Single-AZ RDS, so there is no automatic failover.
