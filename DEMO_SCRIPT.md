# Demo Video Script (target 4:30, limit 3 to 5 minutes)

Language: English or Indonesian, use whichever you speak more smoothly. Below is English; read it naturally, not word for word.

Prepare before recording:
- Resources running, app responding, a few test loans ready.
- Browser tabs open: the web page, EC2 console, RDS console, Secrets Manager, Security groups, VPC.
- Terminal ready with `$HOST` set. Hide passwords and secret values.

## 0:00-0:30 Intro and problem

On screen: architecture diagram.

> "Hi, I'm Dimas, NIM 536904. This is my cosplay costume loan system. A cosplay community lends costumes to members, and tracking it in chat is messy. This API records who borrowed which costume, in what size, and when it is due. It runs on AWS using an EC2 instance and an RDS MySQL database."

## 0:30-1:15 Architecture walk-through

On screen: diagram, point at each part.

> "The browser sends HTTP through the internet gateway to an EC2 instance in a public subnet running Flask and Gunicorn. The app reads the database credentials from Secrets Manager, using the instance's IAM role, so there are no access keys on the server. Then it runs SQL on RDS for MySQL, which sits in a private subnet with public access disabled. The database security group only accepts port 3306 from the web security group."

## 1:15-2:45 Live app demo

On screen: web page, then terminal.

1. Open the page, add a loan (create), show it in the list.
2. Open one loan (read) using `curl` or the page.
3. Mark it returned (update).
4. Delete a wrong entry (delete), show 404 afterwards.
5. Send one invalid request (for example size `XXXL`) and show the 400.

> "Here I create a loan... read it back... mark it as returned... and delete it. Invalid input like an unknown size is rejected with a 400."

## 2:45-3:30 Persistence and recovery

On screen: terminal and EC2 console.

> "To show data persistence, I create a loan, restart the application, and the loan is still there because it is stored in RDS, not on the web server."

Optional: show the SELECT on the table. Mention the recovery scenario you tested.

## 3:30-4:15 AWS Console walk-through

Show quickly, about 10 seconds each:
- **VPC:** subnets (2 public, 2 private), internet gateway, no NAT.
- **EC2:** the instance, IAM role attached, security group.
- **Security groups:** web SG (80), DB SG (3306 from web SG).
- **RDS:** instance, Single-AZ, "Publicly accessible: No".
- **Secrets Manager:** `cosplay-loans/db` (do not reveal the value).

## 4:15-4:50 Design choices and trade-offs

> "I chose a cloud VM with a relational database because loan records are structured and a table fits well. Separating the server and database lets me change each independently. The trade-offs: both resources cost budget while running, I maintain the operating system, and a single instance with a Single-AZ database is not highly available. Security-wise, I kept the database private and used Secrets Manager. Limitations are HTTP only, no authentication, and the admin database account. Next steps would be HTTPS, authentication and a least-privilege database user."

## 4:50-5:00 Close

> "Thank you. After this recording I stop and delete the AWS resources to avoid charges."

Tips:
- Record at 1080p, mic close, no passwords on screen.
- Do one practice run, then cut anything over 5:00.
- Check the video link is accessible without login before submitting.
