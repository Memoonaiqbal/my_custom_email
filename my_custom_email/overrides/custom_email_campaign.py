import frappe
from frappe.utils import add_days, getdate, today
from erpnext.crm.doctype.email_campaign.email_campaign import EmailCampaign
from frappe.core.doctype.communication.email import make


class CustomEmailCampaign(EmailCampaign):
    def validate(self):
        """Run normal validation + custom Day 0/Day N sending logic"""
        super().validate()

        schedules = self.get("email_campaign_schedules") or []

        if not schedules:
            # No schedule rows, skip sending
            return

        for schedule in schedules:
            send_after_days = schedule.get("send_after_days", 0)

            if send_after_days == 0:
                # Send immediately, bypass queue
                self.send_campaign_email(schedule, immediate=True)
            else:
                scheduled_date = add_days(getdate(self.start_date), send_after_days)
                if getdate(today()) == scheduled_date:
                    # Normal queued sending for future days
                    self.send_campaign_email(schedule, immediate=False)

    def send_campaign_email(self, schedule, immediate=False):
        """Send campaign email"""
        recipients = self.get_recipients() or []

        if not recipients:
            frappe.msgprint("⚠️ No recipients found for this campaign")
            return

        for email in recipients:
            if immediate:
                # Send instantly
                frappe.sendmail(
                    recipients=email,
                    subject=schedule.get("subject") or "Test Subject",
                    message=schedule.get("message") or "<p>Test Message</p>",
                    reference_doctype=self.doctype,
                    reference_name=self.name,
                )
            else:
                # Add to queue (normal scheduled sending)
                make(
                    recipients=email,
                    sender=None,
                    subject=schedule.get("subject") or "Test Subject",
                    content=schedule.get("message") or "<p>Test Message</p>",
                    doctype=self.doctype,
                    name=self.name,
                )

        frappe.msgprint(f"📨 Sent '{schedule.get('subject')}' to {len(recipients)} recipients")

    def get_recipients(self):
        """Fetch recipients based on campaign target"""
        recipients = []

        try:
            if self.email_campaign_for == "Lead":
                leads = frappe.get_all("Lead", filters={"status": "Lead"}, fields=["email_id"])
                recipients = [l.email_id for l in leads if l.email_id]

            elif self.email_campaign_for == "Customer":
                customers = frappe.get_all("Customer", fields=["email_id"])
                recipients = [c.email_id for c in customers if c.email_id]

            elif self.email_campaign_for == "Email Group":
                if not self.email_group:
                    return []
                members = frappe.get_all(
                    "Email Group Member",
                    filters={"email_group": self.email_group},
                    fields=["email"]
                )
                recipients = [m.email for m in members if m.email]

        except Exception:
            frappe.log_error(frappe.get_traceback(), "Error in get_recipients")

        return recipients