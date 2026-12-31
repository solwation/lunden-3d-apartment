// #3477: one account per player name. The same letters are the same account, whatever their case and the spaces round
// them; '' = anonymous, which is never an account. Shared by the page and the Worker (cloudflare/accounts.js).
export const accountKey = (name) => typeof name === 'string'
  ? name.replace(/[\u0000-\u001f<>&"]/g, '').trim().slice(0, 20).trim().normalize('NFC').toLowerCase() : '';
