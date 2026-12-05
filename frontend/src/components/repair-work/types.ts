/** An action offered on the repair work page (side panel and mobile menu). */
export interface QuickAction {
  key: string
  title: string
  icon: string
  loading: boolean
  run: () => void
  secondaryAction?: QuickAction
}
