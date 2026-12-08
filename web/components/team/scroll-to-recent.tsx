"use client"

import { type ReactNode, useLayoutEffect, useRef } from "react"

/**
 * The schedule strip's scroller (#222): before the first paint it scrolls so the tile marked
 * `data-recent` (the most recent finished game) sits at the left edge. The browser stops the
 * scroll at the end, so a finished season opens on its last games. No marked tile (nothing
 * played yet): it stays at the start.
 */
export function ScrollToRecent({
  className,
  children,
}: {
  className?: string
  children: ReactNode
}) {
  const ref = useRef<HTMLOListElement>(null)
  useLayoutEffect(() => {
    const list = ref.current
    const recent = list?.querySelector<HTMLElement>("[data-recent]")
    if (list && recent) list.scrollLeft = recent.offsetLeft
  }, [])
  return (
    <ol ref={ref} aria-label="Schedule" className={className}>
      {children}
    </ol>
  )
}
