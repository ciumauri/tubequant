"use client";

import {
  createContext,
  useContext,
  useState,
  useEffect,
  type ReactNode,
} from "react";
import { useRouter } from "next/navigation";
import { toast } from "@/lib/utils/toast";
import {
  login as apiLogin,
  getStoredUser,
  getCurrentUser,
  isAuthenticated,
  logout as apiLogout,
  type LoginData,
} from "@/lib/api/auth";
import type { User } from "@/lib/types";

interface AuthContextType {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (data: LoginData) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  useEffect(() => {
    const stored = getStoredUser();
    if (stored && isAuthenticated()) {
      setUser(stored);
      getCurrentUser()
        .then((u) => (u ? setUser(u) : setUser(null)))
        .catch(() => setUser(null))
        .finally(() => setIsLoading(false));
    } else {
      setIsLoading(false);
    }
  }, []);

  const login = async (data: LoginData) => {
    const auth = await apiLogin(data);
    if (typeof window !== "undefined") {
      localStorage.setItem("access_token", auth.access_token);
      if (auth.refresh_token) localStorage.setItem("refresh_token", auth.refresh_token);
      localStorage.setItem("user", JSON.stringify(auth.user));
    }
    setUser(auth.user);
    toast.success("Login realizado!", { description: `Bem-vindo, ${auth.user.email}` });
    router.push("/");
  };

  const logout = () => {
    apiLogout();
    setUser(null);
    toast.info("Logout realizado");
    router.push("/");
  };

  const refreshUser = async () => {
    const u = await getCurrentUser();
    setUser(u);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated: !!user,
        login,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (ctx === undefined) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
