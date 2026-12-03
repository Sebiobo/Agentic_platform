import { Route, Routes } from "react-router-dom";
import { ChatProvider } from "./features/chat/ChatProvider";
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
            <PublicPage />
          </ChatProvider>
        }
      />
      <Route path="/signin" element={<SignInPage />} />
      <Route path="/signup" element={<SignUpPage />} />
    </Routes>
  );
}