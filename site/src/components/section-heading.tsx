type SectionHeadingProps = {
  index: string;
  eyebrow: string;
  title: string;
  description: string;
};

export function SectionHeading({ index, eyebrow, title, description }: SectionHeadingProps) {
  return (
    <div className="grid gap-5 md:grid-cols-12 md:gap-8">
      <div className="flex items-center gap-3 md:col-span-3 md:items-start">
        <span className="font-mono text-xs text-primary">/{index}</span>
        <span className="mt-px text-[11px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">{eyebrow}</span>
      </div>
      <div className="md:col-span-9">
        <h2 className="max-w-2xl text-balance text-3xl font-medium leading-[1.08] tracking-[-0.04em] text-foreground sm:text-[32px]">{title}</h2>
        <p className="mt-4 max-w-2xl text-pretty text-[15px] leading-7 text-muted-foreground">{description}</p>
      </div>
    </div>
  );
}
