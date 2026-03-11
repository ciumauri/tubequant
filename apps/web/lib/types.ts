export interface User {
  id: string;
  email: string;
  role: string;
  subscription_plan?: string;
  trial_ends_at?: string | null;
}
