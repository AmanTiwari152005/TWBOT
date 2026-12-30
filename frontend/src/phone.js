// Mirrors normalize_phone_number in backend/chat/serializers.py.
// Returns an Indian mobile as 10 digits, a Qatar number as +974XXXXXXXX, otherwise ''.
export function normalizePhoneNumber(value) {
  const trimmed = value.trim();

  if (!/^\+?[\d\s().-]+$/.test(trimmed)) {
    return '';
  }

  let digits = trimmed.replace(/\D/g, '');

  // Qatar needs its country code: 8 bare digits could be a mistyped Indian number.
  const qatar = digits.replace(/^00/, '');
  if (/^974[3-7]\d{7}$/.test(qatar)) {
    return `+${qatar}`;
  }
  if (qatar.startsWith('974') && /^(\+|00)/.test(trimmed)) {
    return '';
  }

  if (digits.startsWith('91') && digits.length === 12) {
    digits = digits.slice(2);
  }

  digits = digits.replace(/^0+/, '');

  return /^[6-9]\d{9}$/.test(digits) ? digits : '';
}
