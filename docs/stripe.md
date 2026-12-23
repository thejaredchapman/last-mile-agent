# Stripe sandbox setup

1. Run `make setup` from the project root. Keep all settings in the ignored `.env` file.
2. In your Stripe sandbox, open **Settings → Billing → Customer portal**. Enable payment method updates. Activate the [shareable login link](https://docs.stripe.com/customer-management/activate-no-code-customer-portal). Paste the plain test URL into `STRIPE_PORTAL_URL`. The app offers the portal only after verifying that a payment needs a payment method.
3. For payment lookup, follow the next two steps. Without a verified match, the resident sees a request to contact staff.
4. Create a [restricted sandbox key](https://docs.stripe.com/keys) with read access to Payment Intents only. Store it in `STRIPE_READ_KEY`. In the sandbox, identify an existing test payment and copy its PaymentIntent ID. Map it to a fictional local reference in `.env`. Replace both example values with your own.

   ```dotenv
   STRIPE_PAYMENT_MAP='{"demo-1":"pi_YourPaymentId"}'
   ```

5. Run `make stripe` and ask “Did my rent payment go through?” Supply the matching reference when prompted. Check that the reference matches the resident and billing period before sharing only the resident section. Each lookup describes one linked payment. The program sends no messages.

The latest payment status controls the reply, even if the question mentions an earlier decline.
Successful USD payments show the amount received. Only `requires_payment_method` can include
the configured portal link. Updating a card does not retry the payment. For additional verification,
residents are directed to staff because the shared portal cannot authenticate a particular payment.

The assistant keeps IDs and Dashboard links in the staff section. It never accepts payment IDs from the description, initiates charges or issues refunds. Refund requests and urgent issues skip Stripe entirely. Maintenance guidance stays local and does not notify anyone.

## Resident rent page

The first portal setup associates the existing sandbox references `apartment-204` and
`apartment-204-jan` with resident204 for December 2026 and January 2027. The portal stores
the payment IDs at setup. Changing an existing reference to a different ID in `.env` will
cause the lookup to fail closed until the account mapping has been reviewed. The resident
cannot supply a payment ID or select another account.

**Make a payment** opens the signed-in resident’s payment page. Existing standalone
payments have no invoice checkout link. To offer a sandbox payment for a new period:

1. Create a **sandbox** rent invoice for the same Stripe customer as the existing payments.
   Use manual collection and finalize it. Avoid sending emails or initiating a charge.
2. Enable Invoices read access on the restricted sandbox key in addition to Payment Intents read.
3. Supply the actual invoice ID and new period in the local `.env` and restart `make ui`.

```dotenv
STRIPE_RENT_INVOICES='{"resident204":{"February 2027":"in_ReplaceWithSandboxInvoiceId"}}'
```

The checkout button appears only for an open invoice with an outstanding amount,
a matching customer and a Stripe-hosted sandbox URL. An existing linked period is excluded.
Review the period and amount on Stripe before submitting. Stripe handles checkout.
The app makes read-only API requests and never initiates a payment or refund.
