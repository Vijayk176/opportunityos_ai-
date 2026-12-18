const STEPS = [
  { title: "Hard rules first", text: "SQL checks degree level, CGPA, nationality and deadline. Failing a mandatory rule always excludes." },
  { title: "Keyword match", text: "PostgreSQL full-text search ranks listings that mention your interests." },
  { title: "Semantic match", text: "pgvector compares the meaning of your interests with each description." },
  { title: "Explained ranking", text: "You see every score component and every rule result, never an unexplained number." },
];

export function HowItWorks() {
  return (
    <section className="border-y bg-secondary/40">
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <h2 className="mb-8 text-2xl font-semibold tracking-tight sm:text-3xl">How recommendations will work</h2>
        <ol className="grid gap-6 md:grid-cols-4">
          {STEPS.map((step, i) => (
            <li key={step.title} className="flex flex-col gap-2">
              <span className="flex size-8 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground">
                {i + 1}
              </span>
              <h3 className="font-medium">{step.title}</h3>
              <p className="text-sm text-muted-foreground">{step.text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
