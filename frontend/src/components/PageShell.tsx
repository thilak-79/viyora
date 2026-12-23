import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

interface PageShellProps {
  title: string
  description: string
  category?: string
}

export function PageShell({ title, description, category = 'Module' }: PageShellProps) {
  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-foreground">{title}</h2>
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        </div>
        <Badge variant="secondary" className="w-fit">
          {category}
        </Badge>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Workspace Ready</CardTitle>
          <CardDescription>
            This {title.toLowerCase()} view is ready for data and interactive workflows.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="rounded-md border border-dashed border-border bg-muted/40 p-8 text-center text-sm text-muted-foreground">
            {title} content will appear here.
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
