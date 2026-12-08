# Testing Plan and Evidence Checklist

Replace `$HOST` with the EC2 public IP. Screenshot each step (command and output visible). Save screenshots in `docs/evidence/` with the names shown.

```bash
export HOST=http://<EC2_PUBLIC_IP>
```

## 1. API functionality (screenshots of responses)

| # | Test | Command | Expected | File |
|---|---|---|---|---|
| 1.1 | Create | `curl -i -X POST $HOST/loans -H "Content-Type: application/json" -d '{"costumeName":"Armor Set","characterName":"Test Knight","size":"M","borrowerName":"Test User","borrowerId":"B001","loanDate":"2026-12-01","dueDate":"2026-12-08"}'` | 201, body has `loanId`, status BORROWED | 1-1-create.png |
| 1.2 | Read | `curl -i $HOST/loans/<loanId>` | 200 and the same loan | 1-2-read.png |
| 1.3 | List | `curl -i $HOST/loans` | 200, list contains the loan | 1-3-list.png |
| 1.4 | Update | `curl -i -X PUT $HOST/loans/<loanId> -H "Content-Type: application/json" -d '{"status":"RETURNED"}'` | 200, status RETURNED | 1-4-update.png |
| 1.5 | Delete | `curl -i -X DELETE $HOST/loans/<loanId>` | 204, no body | 1-5-delete.png |
| 1.6 | Read deleted | `curl -i $HOST/loans/<loanId>` | 404 | 1-6-notfound.png |
| 1.7 | Web page | Open `$HOST/` in a browser, add and list a loan | Form works, list shows the loan | 1-7-web.png |

The web page at `$HOST/` also has a **Run test** button. It calls `/health`, then create, read, update, delete and a final read (404), and prints every status and body. One screenshot of this output is good evidence for section 1 (file: 1-8-run-test.png).

## 2. Input validation (error paths)

Errors have the form `{"error": "..."}`.

| # | Test | Payload change | Expected |
|---|---|---|---|
| 2.1 | Missing required field | omit `borrowerName` | 400 `'borrowerName' is required` |
| 2.2 | Invalid size | `"size":"XXXL"` | 400 `size must be one of XS, S, M, L, XL, XXL` |
| 2.3 | Due date before loan date | `"dueDate":"2026-11-01"` | 400 `dueDate cannot be before loanDate` |
| 2.4 | Bad date format | `"loanDate":"01-12-2026"` | 400 `dates must use YYYY-MM-DD` |
| 2.5 | Invalid status | `"status":"LOST"` | 400 `status must be BORROWED or RETURNED` |
| 2.6 | Body is not a JSON object | `-d '[1,2]'` | 400 `body must be a JSON object` |
| 2.7 | Unknown id on read, update and delete | use a random UUID | 404 `loan not found` |
| 2.8 | Empty update body | `PUT` with `{}` | 400 |

## 3. Data persistence

1. Create a loan and note its `loanId`.
2. In RDS, check the row (from the EC2 instance): `mysql -h <RDS_ENDPOINT> -u <USER> -p -e "SELECT * FROM loans;" <DB>` (screenshot, hide the password).
3. Restart the app: `sudo systemctl restart <service>` (or reboot the instance from the console).
4. Call `GET /loans/<loanId>` again. The loan must still be there (screenshot).

Evidence: 3-1-db-row.png, 3-2-after-restart.png.

## 4. Security tests

| # | Test | How | Expected | Evidence |
|---|---|---|---|---|
| 4.1 | Database not reachable from the internet | From your laptop: `nc -vz <RDS_ENDPOINT> 3306` | Times out or refused | Terminal screenshot |
| 4.2 | RDS public access is off | Console, RDS, Connectivity: "Publicly accessible: No" | No | Console screenshot |
| 4.3 | Security group rules | Console, EC2, Security groups: web SG allows 80 only, DB SG allows 3306 from web SG only | Matches design | Screenshot of both |
| 4.4 | No SSH exposed | `nc -vz <EC2_PUBLIC_IP> 22` | Times out | Terminal screenshot |
| 4.5 | SQL injection | `curl -i "$HOST/loans/1%27%20OR%20%271%27=%271"` and a POST with `"costumeName":"x'); DROP TABLE loans;--"` | 404 or 400 and the table is intact (re-run list) | Screenshots |
| 4.6 | No credentials in the repo | `git grep -iE "password|secret|AKIA" ` and `git log -p | grep -iE "password|AKIA"` | Nothing sensitive | Terminal screenshot |
| 4.7 | Credentials come from Secrets Manager | Show the secret exists (values hidden) and the instance profile on EC2 | Present | Console screenshot |

Be honest in the README about what is not covered: no HTTPS, no authentication, admin DB account.

## 5. Failure and recovery

| # | Scenario | Steps | Expected |
|---|---|---|---|
| 5.1 | App process crash | `sudo systemctl stop <service>`, call the API (fails), then `sudo systemctl start <service>` | API returns, old data still present |
| 5.2 | EC2 reboot | Reboot the instance from the console and wait | Service auto-starts (if enabled), data intact |
| 5.3 | Database unavailable | Stop the RDS instance (or break the secret), call `GET /health` and `POST /loans` | Clean error (500), no crash. Restart RDS, then the API recovers |
| 5.4 | Backup restore (optional) | Take an RDS snapshot, delete a row, describe the restore path | Shows recovery option |

Record the commands and the before/after screenshots. For 5.3, note that RDS restart takes several minutes, so cut it in the video or use the secret scenario.

## 6. Before submitting

- Make sure the deployed `app.py` has the shortened `/health` error response (`{"status":"error"}` only, no `detail`), and that it matches the repo.
- Remove the temporary SSH rule (port 22) from `cosplay-web-sg`.
- Repo and video links are public or accessible to evaluators.
- No keys or passwords in code, `.env` or git history.
- Cleanup done after all evidence and the video are captured.
