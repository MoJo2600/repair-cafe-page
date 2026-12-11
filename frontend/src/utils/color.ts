export function colorWithAlpha(color: string, alpha: number): string {
  const shortMatch = /^#([a-f\d])([a-f\d])([a-f\d])$/i.exec(color)
  const match = shortMatch
    ? [shortMatch[0], shortMatch[1].repeat(2), shortMatch[2].repeat(2), shortMatch[3].repeat(2)]
    : /^#([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(color)

  if (!match) throw new Error(`Unsupported color format "${color}"`)
  return `rgba(${Number.parseInt(match[1], 16)}, ${Number.parseInt(match[2], 16)}, ${Number.parseInt(match[3], 16)}, ${alpha})`
}
