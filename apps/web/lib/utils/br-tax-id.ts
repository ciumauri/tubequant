/** Apenas dígitos, até 14 (CNPJ). */
export function digitsOnlyTaxId(value: string): string {
  return value.replace(/\D/g, '').slice(0, 14)
}

/** Máscara dinâmica CPF (11) ou CNPJ (14). */
export function maskBrTaxIdInput(raw: string): string {
  const d = digitsOnlyTaxId(raw)
  if (d.length <= 11) {
    if (d.length <= 3) return d
    if (d.length <= 6) return `${d.slice(0, 3)}.${d.slice(3)}`
    if (d.length <= 9) return `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6)}`
    return `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6, 9)}-${d.slice(9, 11)}`
  }
  const c = d.slice(0, 14)
  if (c.length <= 2) return c
  if (c.length <= 5) return `${c.slice(0, 2)}.${c.slice(2)}`
  if (c.length <= 8) return `${c.slice(0, 2)}.${c.slice(2, 5)}.${c.slice(5)}`
  if (c.length <= 12) return `${c.slice(0, 2)}.${c.slice(2, 5)}.${c.slice(5, 8)}/${c.slice(8)}`
  return `${c.slice(0, 2)}.${c.slice(2, 5)}.${c.slice(5, 8)}/${c.slice(8, 12)}-${c.slice(12, 14)}`
}

export function validateCPF(cpf: string): boolean {
  const s = digitsOnlyTaxId(cpf)
  if (s.length !== 11) return false
  if (/^(\d)\1{10}$/.test(s)) return false
  let sum = 0
  for (let i = 0; i < 9; i++) sum += parseInt(s.charAt(i), 10) * (10 - i)
  let d1 = 11 - (sum % 11)
  if (d1 >= 10) d1 = 0
  if (d1 !== parseInt(s.charAt(9), 10)) return false
  sum = 0
  for (let i = 0; i < 10; i++) sum += parseInt(s.charAt(i), 10) * (11 - i)
  let d2 = 11 - (sum % 11)
  if (d2 >= 10) d2 = 0
  return d2 === parseInt(s.charAt(10), 10)
}

export function validateCNPJ(cnpj: string): boolean {
  const s = digitsOnlyTaxId(cnpj)
  if (s.length !== 14) return false
  if (/^(\d)\1{13}$/.test(s)) return false

  let len = s.length - 2
  let nums = s.substring(0, len)
  const digs = s.substring(len)
  let sum = 0
  let pos = len - 7
  for (let i = len; i >= 1; i--) {
    sum += parseInt(nums.charAt(len - i), 10) * pos--
    if (pos < 2) pos = 9
  }
  let res = sum % 11 < 2 ? 0 : 11 - (sum % 11)
  if (res !== parseInt(digs.charAt(0), 10)) return false

  len += 1
  nums = s.substring(0, len)
  sum = 0
  pos = len - 7
  for (let i = len; i >= 1; i--) {
    sum += parseInt(nums.charAt(len - i), 10) * pos--
    if (pos < 2) pos = 9
  }
  res = sum % 11 < 2 ? 0 : 11 - (sum % 11)
  return res === parseInt(digs.charAt(1), 10)
}

/** CPF ou CNPJ válido conforme quantidade de dígitos. */
export function validateBrTaxId(formattedOrDigits: string): boolean {
  const s = digitsOnlyTaxId(formattedOrDigits)
  if (s.length === 11) return validateCPF(s)
  if (s.length === 14) return validateCNPJ(s)
  return false
}
