export const CATEGORIES = {
  fixed_deposits_wealth: {
    label: 'Fixed Deposits',
    questions: ['What is the minimum fixed deposit amount?', 'What happens if I break my FD early?'],
    followUps: ['What about senior citizens?', 'Is there any penalty?'],
  },
  payments_upi: {
    label: 'Payments and UPI',
    questions: ['What is the daily UPI limit?', 'My UPI payment failed but money was debited. What happens?'],
    followUps: ['What if it is delayed?', 'How do I dispute it?'],
  },
  credit_cards: {
    label: 'Credit Cards',
    questions: ['What credit cards are available and what are their fees?', 'When is the Luxe card fee waived?'],
    followUps: ['And what about lounge access?', 'What is its forex markup?'],
  },
  savings_banking: {
    label: 'Savings Accounts',
    questions: ['How is savings account interest calculated?', 'What are the ATM withdrawal charges?'],
    followUps: ['Is there a minimum balance for it?', 'What about the debit card fee?'],
  },
  personal_loans: {
    label: 'Personal Loans',
    questions: ['What are the foreclosure charges for a personal loan?', 'What CIBIL score do I need for a loan?'],
    followUps: ['Is there any GST on it?', 'What about part-prepayment?'],
  },
  kyc_security: {
    label: 'KYC and Security',
    questions: ['What do I need for Video KYC?', 'What should I do if I report fraud?'],
    followUps: ['What are the timings for it?', 'What is my liability in that case?'],
  },
}
