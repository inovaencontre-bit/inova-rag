type SkeletonProps = { variant: 'answer' | 'card' | 'line'; label?: string };

const Bar = ({ className }: { className: string }) => <span className={`skeleton block rounded-sm ${className}`} />;

/** Brilho suave da esquerda para a direita, 1,5 s (some com prefers-reduced-motion). aria-busy no container. */
export function Skeleton({ variant, label = 'Carregando' }: SkeletonProps) {
  return (
    <div aria-busy="true" aria-label={label} role="status" className="flex flex-col gap-3">
      {variant === 'line' && <Bar className="h-3 w-full" />}
      {variant !== 'line' && (
        <>
          <Bar className="h-3 w-4/5" />
          <Bar className="h-3 w-full" />
          <Bar className="h-3 w-3/5" />
        </>
      )}
      {variant === 'answer' && (
        <>
          <div className="mt-2 flex items-center gap-3 rounded-lg border border-border-default p-4">
            <Bar className="h-5 w-5" />
            <div className="flex flex-1 flex-col gap-2">
              <Bar className="h-3 w-3/4" />
              <Bar className="h-3 w-1/2" />
            </div>
            <Bar className="h-6 w-20 rounded-full" />
          </div>
          <div className="flex gap-2">
            <Bar className="h-8 w-28 rounded-md" />
            <Bar className="h-8 w-28 rounded-md" />
          </div>
        </>
      )}
    </div>
  );
}
