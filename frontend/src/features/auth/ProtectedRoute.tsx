import { Navigate, Outlet } from "react-router-dom";
import AuthLoading from "./components/AuthLoading";
import { useAuth } from "./useAuth";

export default function ProtectedRoute() {
  const { user, loading } = useAuth();

  if (loading) return <AuthLoading />;
  if (!user) return <Navigate to="/signin" replace />;
  return <Outlet />;
}
