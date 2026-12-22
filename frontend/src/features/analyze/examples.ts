/** Example inputs only. Nothing here says what the backend should answer. */
export interface Example { label: string; sender: string; recipients: string; subject: string; body: string }
export const EXAMPLES: Example[] = [
  { label: "Promotional fake urgency", sender: "offers@example.com", recipients: "info@example.com", subject: "URGENT!!! 70% discount on premium plans", body: "Act now! Get 70% off on all premium plans. Limited time offer. Use code SAVE70 before midnight.\n\nUnsubscribe" },
  { label: "Hidden production outage", sender: "rahul.verma@example.com", recipients: "support@example.com", subject: "Production server", body: "Hi,\n\nOur production server has stopped responding. Customers see a blank page on the site.\n\nRahul Verma\nSuvarna Textiles" },
  { label: "Refund follow-up", sender: "ananya.iyer@example.com", recipients: "accounts@example.com", subject: "Third reminder: refund for order ORD-55120", body: "Hello,\n\nThis is my third reminder. The refund of ₹24,500 for order ORD-55120 has not been received. Please process it.\n\nRegards,\nAnanya Iyer" },
  { label: "Multiple requested actions", sender: "vikram.nair@example.com", recipients: "support@example.com", subject: "Three requests", body: "Hello,\n\nPlease refund my payment, reset my password and send the updated invoice.\n\nVikram Nair" },
  { label: "Financial deadline", sender: "meera.joshi@example.com", recipients: "accounts@example.com", subject: "GST filing tomorrow", body: "Dear Finance,\n\nThe tax amount on INV-20481 is wrong. Please correct the invoice before 5 PM tomorrow, otherwise we miss the filing.\n\nMeera Joshi\nKaveri Instruments" },
  { label: "Unclear department", sender: "sana.khan@example.com", recipients: "info@example.com", subject: "Regarding the account", body: "Somebody should look at the account. I am not sure whose job it is.\n\nSana Khan" },
];
