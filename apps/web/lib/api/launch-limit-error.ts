/**
 * Erro lançado quando o limite de slots de lançamento do plano é atingido (HTTP 402).
 * Em módulo separado para evitar problemas de codegen do Turbopack com export class.
 */
export interface LaunchLimitExceededError {
  error_code: 'LAUNCH_LIMIT_EXCEEDED'
  plan: string
  limit: number
  current: number
  upgrade_to: string
}

export class LaunchLimitError extends Error {
  constructor(public readonly info: LaunchLimitExceededError) {
    super('LAUNCH_LIMIT_EXCEEDED')
    this.name = 'LaunchLimitError'
  }
}
