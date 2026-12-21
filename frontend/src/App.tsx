import { Route, Routes } from "react-router-dom";
import { BuildProvider } from "./features/builds/BuildProvider";
import { ChatProvider } from "./features/chat/ChatProvider";
import { PlannerProvider } from "./features/planner/PlannerProvider";
import PublicPage from "./pages/public/PublicPage";
import SignInPage from "./pages/signin/SignInPage";
import SignUpPage from "./pages/signup/SignUpPage";

export default function App() {
  return (
    <Routes>
      <Route
        path="/"
        element={
          <ChatProvider>
            <PlannerProvider>
              <BuildProvider>
                <PublicPage />
              </BuildProvider>
            </PlannerProvider>
          </ChatProvider>
        }
      />
      <Route path="/signin" element={<SignInPage />} />
      <Route path="/signup" element={<SignUpPage />} />
    </Routes>
  );
}
