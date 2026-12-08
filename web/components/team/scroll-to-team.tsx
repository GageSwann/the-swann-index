"use client"

import { type ReactNode, useLayoutEffect, useRef } from "react"

/**
 * The conference standings' scroller (#223): when the list is taller than its box, it opens
 * with the team's own row (`aria-current="page"`) in the middle, like the rankings panels'
 * window around the team. The browser stops the scroll at either end, so a team at the top
 * or bottom of its conference opens there. A list that fits never moves.
 */
export function ScrollToTeam({
  label,
  className,
  children,
}: {
  label: string
  className?: string
  children: ReactNode
}) {
  const ref = useRef<HTMLOListElement>(null)
  useLayoutEffect(() => {
    const list = ref.current
    const row = list?.querySelector<HTMLElement>("[aria-current=page]")?.closest("li")
    if (!list || !row || list.scrollHeight <= list.clientHeight) return
    list.scrollTop = row.offsetTop - (list.clientHeight - row.offsetHeight) / 2
  }, [])
  return (
    <ol ref={ref} aria-label={label} className={className}>
      {children}
    </ol>
  )
}
