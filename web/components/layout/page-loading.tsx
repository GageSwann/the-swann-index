import type { ReactNode } from "react"

import { PageHeading } from "./page-heading"

/**
 * A page's loading state (its `<Suspense>` fallback): at least a screen tall, so the footer
 * stays below the fold while content streams in and can't be pushed around (layout shift,
 * decision #87). Finished pages end at their content, with the footer right under it (#219).
 */
export function PageLoading({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="min-h-svh">
      <PageHeading title={title}>{children}</PageHeading>
    </div>
  )
}
