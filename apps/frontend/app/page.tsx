"use client";

import Link from "next/link";
import { useAuth } from "@/lib/contexts/auth-context";
import { Button } from "@/components/ui/button";
import { BarChart3 } from "lucide-react";

export default function HomePage() {
  const { user, isLoading } = useAuth();

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-8 bg-background px-4">
      <div className="flex items-center gap-2">
        <BarChart3 className="h-10 w-10 text-brand" />
        <span className="text-2xl font-semibold tracking-tight">TubeQuant</span>
      </div>
      <p className="text-center text-muted-foreground">
        Monitoramento estratégico de YouTube — VPH e outliers.
      </p>
      <div className="flex flex-col gap-3 sm:flex-row">
        {!isLoading && !user && (
          <>
            <Button asChild variant="default">
              <Link href="/login">Entrar</Link>
            </Button>
            <Button asChild variant="outline">
              <Link href="/cadastro">Cadastre-se</Link>
            </Button>
          </>
        )}
        {!isLoading && user && (
          <Button asChild variant="default">
            <Link href="/dashboard">Dashboard</Link>
          </Button>
        )}
      </div>
    </div>
  );
}
