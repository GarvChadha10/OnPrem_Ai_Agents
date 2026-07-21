# Enterprise Corp IT Policies

## 1. Password Policy and Self-Service Reset

Security is paramount at Enterprise Corp. All employees must adhere to the following password policy:
- **Complexity Requirements:** Passwords must be at least 12 characters long and include a mix of uppercase letters, lowercase letters, numbers, and special characters.
- **Rotation:** Passwords must be changed every 90 days.
- **Self-Service Reset:** If you forget your password or get locked out, you can reset it via the Self-Service Portal at `https://identity.enterprise-corp.com/reset`. You will need access to your registered secondary email or SMS device for Multi-Factor Authentication (MFA).
- **Prohibitions:** Never share your password with anyone, including IT Support. IT Support will NEVER ask for your password. Do not reuse your previous 5 passwords.

## 2. VPN Setup and Usage

Enterprise Corp provides a secure Virtual Private Network (VPN) for accessing internal resources while working remotely.
- **Eligibility:** VPN access is provisioned automatically for all full-time employees upon onboarding.
- **Setup Instructions:** 
  1. Download the Enterprise VPN Client from the IT Portal.
  2. Install the application and open it.
  3. Enter the server address: `vpn.enterprise-corp.com`.
  4. Log in using your standard corporate credentials.
  5. Approve the login request on your MFA authenticator app.
- **Usage:** You must connect to the VPN whenever accessing internal source code repositories, staging servers, or the intranet portal from a public or home network. 
- **Troubleshooting:** If the VPN fails to connect, try restarting the VPN client, checking your internet connection, or completely restarting your laptop. If the issue persists, create an IT Ticket.

## 3. Standard Software Catalog

Enterprise Corp provides a curated list of approved software applications that are pre-licensed and available for download.
- **Productivity:** Microsoft Office 365, Slack, Zoom
- **Development:** JetBrains suite, Visual Studio Code, Docker Desktop
- **Design:** Figma, Adobe Creative Cloud (Requires approval)
- **How to Install:** Open the 'Enterprise App Center' installed on your laptop to browse and install approved software without needing admin rights.
- **Requesting Additions:** If you need software that is not in the App Center, use the IT Access Request Tool to request a specific software license. Provide a business justification. Unauthorized or pirated software is strictly prohibited.

## 4. Hardware Refresh Cycle

To ensure employees have performant tools, Enterprise Corp follows a standard hardware refresh cycle.
- **Laptops:** Eligible for refresh every 3 years from the date of issue. Standard issue is a MacBook Pro M-series or a ThinkPad T-series, depending on your role.
- **Monitors & Peripherals:** Eligible for refresh every 4 years.
- **Process:** You will receive an automated email 30 days before your hardware is due for a refresh. 
- **Damage/Loss:** If your hardware is physically damaged, lost, or stolen, report it immediately by creating an IT Ticket so we can remotely lock the device and issue a replacement.

## 5. Escalation SLAs (Service Level Agreements)

The IT Support team categorizes tickets by severity. Resolution times depend on this severity.
- **High Severity:** Critical system outage affecting multiple users or a complete work stoppage for an individual (e.g., laptop won't boot, entire office network down). 
  - *Response SLA:* 15 minutes
  - *Resolution SLA:* 4 hours
- **Medium Severity:** Partial degradation of service where workarounds exist (e.g., specific application crashing, slow VPN).
  - *Response SLA:* 2 hours
  - *Resolution SLA:* 24 hours
- **Low Severity:** Non-critical requests, informational queries, or minor inconveniences (e.g., request for an extra charger, software installation inquiry).
  - *Response SLA:* 8 hours
  - *Resolution SLA:* 3 business days

## 6. Printer and Network Troubleshooting Basics

If you are experiencing issues with office networks or printers, try these basic steps before opening a ticket:
- **Wi-Fi:** Ensure you are connected to the `Corp-Secure` network, not the `Corp-Guest` network. If you cannot connect, 'Forget' the network in your Wi-Fi settings and re-authenticate using your corporate credentials.
- **Printers:** 
  - The standard office printers are named `FloorX-PrinterY`. 
  - Ensure the printer is powered on and has paper.
  - If a print job is stuck, try cancelling it from your computer and resending it.
  - Do not attempt to clear complex paper jams yourself; please create an IT Ticket.
