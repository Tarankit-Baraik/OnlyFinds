import { ButtonLink, Container } from "./ui";

export default function NotFound() {
  return (
    <Container className="flex flex-col items-start gap-6 py-32">
      <p className="text-xs font-medium uppercase tracking-[0.14em] text-muted">404</p>
      <h1 className="font-serif text-6xl tracking-tight">Nothing found here.</h1>
      <p className="max-w-md text-muted">This page doesn&apos;t exist, but your next find is one click away.</p>
      <div className="flex gap-3">
        <ButtonLink href="/discover" variant="primary">Go to Discover</ButtonLink>
        <ButtonLink href="/docs">Knowledge base</ButtonLink>
      </div>
    </Container>
  );
}
