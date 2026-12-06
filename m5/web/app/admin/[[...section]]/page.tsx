import { Admin } from "@/components/admin";

export default async function Page({ params, searchParams }: {
  params: Promise<{ section?: string[] }>;
  searchParams: Promise<{ trace?: string }>;
}) {
  const [route, query] = await Promise.all([params, searchParams]);
  return <Admin area={route.section?.[0] || "overview"} initialTrace={query.trace} />;
}
