# Vanman manual M-Pesa Send Money

## Configuration
Set `VANMAN_MANUAL_MPESA_NUMBER=0700246288` in the Render web service environment, then redeploy. Keep the number out of source control and never add M-Pesa credentials to this setting.

## Customer flow
1. A customer with an accepted, unpaid service quote can choose Send Money.
2. The portal displays the configured phone number and exact agreed amount.
3. The customer submits the sending phone, amount and M-Pesa transaction code.
4. The submission is stored as PENDING. The quote remains UNPAID.

## Administrator verification
Open `/admin/manual-mpesa-payments` while signed in as an administrator. Independently check the receipt in the official M-Pesa account or statement. Confirm the receipt is genuine, the amount and sender match, the recipient is the configured Vanman number, and the receipt has not already been used. Only then approve it. Reject unmatched or unverifiable submissions.

A customer-submitted code, SMS screenshot, or form entry is not proof of settlement. This manual method has no Safaricom callback or automated bank reconciliation. Do not approve a payment based only on customer-provided evidence.

## Important limitations
- This is a manual Send Money workflow, not Daraja C2B or STK Push.
- It does not establish that the phone number is registered to the business or authorised for business collections; confirm account ownership and Safaricom's applicable business-use terms before launch.
- Keep access to the receiving M-Pesa account restricted and reconcile payments daily.
- Existing Daraja STK Push remains separate and still requires valid shortcode/passkey configuration.
