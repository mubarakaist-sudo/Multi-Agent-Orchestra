import React, { createContext, useContext, useEffect, useState } from "react";
import {
  onAuthStateChanged,
  signInWithEmailAndPassword,
  createUserWithEmailAndPassword,
  sendEmailVerification,
  sendPasswordResetEmail,
  confirmPasswordReset,
  signOut,
  User as FirebaseUser,
} from "firebase/auth";
import { auth } from "../services/firebase";
import {
  UserProfile,
  RegisterPayload,
  LoginPayload,
  ResetPasswordPayload,
  ApiResponse,
} from "../services/authApi";

interface AuthContextType {
  user: UserProfile | null;
  isLoading: boolean;
  login: (payload: LoginPayload) => Promise<ApiResponse<{ user: UserProfile; message: string }>>;
  register: (payload: RegisterPayload) => Promise<ApiResponse<{ user?: UserProfile; message: string; email?: string }>>;
  logout: () => Promise<void>;
  forgotPassword: (email: string) => Promise<ApiResponse<{ message: string }>>;
  resetPassword: (payload: ResetPasswordPayload) => Promise<ApiResponse<{ message: string }>>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function mapFirebaseUser(fbUser: FirebaseUser): UserProfile {
  return {
    id: fbUser.uid,
    email: fbUser.email || "",
    is_email_verified: fbUser.emailVerified,
    created_at: fbUser.metadata.creationTime || "",
  };
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, (fbUser) => {
      if (fbUser && fbUser.emailVerified) {
        setUser(mapFirebaseUser(fbUser));
      } else {
        setUser(null);
      }
      setIsLoading(false);
    });
    return () => unsubscribe();
  }, []);

  const refreshUser = async () => {
    const fbUser = auth.currentUser;
    if (fbUser && fbUser.emailVerified) {
      setUser(mapFirebaseUser(fbUser));
    } else {
      setUser(null);
    }
  };

  const login = async (payload: LoginPayload): Promise<ApiResponse<{ user: UserProfile; message: string }>> => {
    try {
      const cred = await signInWithEmailAndPassword(auth, payload.email, payload.password);
      if (!cred.user.emailVerified) {
        try {
          await sendEmailVerification(cred.user);
        } catch {
          // Ignore rate-limit errors if a verification email was already sent recently
        }
        await signOut(auth);
        setUser(null);
        return {
          success: false,
          statusCode: 403,
          error: "Please verify your email address before logging in.",
        };
      }
      const mapped = mapFirebaseUser(cred.user);
      setUser(mapped);
      return {
        success: true,
        statusCode: 200,
        data: { user: mapped, message: "Sign in successful." },
      };
    } catch (err: any) {
      const code = err?.code || "";
      if (
        code === "auth/wrong-password" ||
        code === "auth/user-not-found" ||
        code === "auth/invalid-credential" ||
        code === "auth/invalid-email"
      ) {
        return {
          success: false,
          statusCode: 401,
          error: "Email or password is incorrect",
        };
      }
      return {
        success: false,
        statusCode: 400,
        error: err?.message || "Email or password is incorrect",
      };
    }
  };

  const register = async (payload: RegisterPayload): Promise<ApiResponse<{ user?: UserProfile; message: string; email?: string }>> => {
    try {
      const cred = await createUserWithEmailAndPassword(auth, payload.email, payload.password);
      await sendEmailVerification(cred.user);
      const userEmail = cred.user.email || payload.email;
      await signOut(auth);
      setUser(null);
      return {
        success: true,
        statusCode: 201,
        data: {
          message: "Verification email sent. Please verify your email before logging in.",
          email: userEmail,
        },
      };
    } catch (err: any) {
      const code = err?.code || "";
      if (code === "auth/email-already-in-use") {
        return {
          success: false,
          statusCode: 409,
          error: "User already exists. Please sign in",
        };
      }
      return {
        success: false,
        statusCode: 400,
        error: err?.message || "Failed to create account. Please try again.",
      };
    }
  };

  const logout = async () => {
    await signOut(auth);
    setUser(null);
  };

  const forgotPassword = async (email: string): Promise<ApiResponse<{ message: string }>> => {
    try {
      await sendPasswordResetEmail(auth, email);
      return {
        success: true,
        statusCode: 200,
        data: { message: "If an account exists for this email, a password reset link has been sent." },
      };
    } catch (err: any) {
      const code = err?.code || "";
      if (code === "auth/user-not-found") {
        // Avoid email enumeration while keeping UX consistent
        return {
          success: true,
          statusCode: 200,
          data: { message: "If an account exists for this email, a password reset link has been sent." },
        };
      }
      return {
        success: false,
        statusCode: 400,
        error: err?.message || "Failed to send password reset email.",
      };
    }
  };

  const resetPassword = async (payload: ResetPasswordPayload): Promise<ApiResponse<{ message: string }>> => {
    try {
      await confirmPasswordReset(auth, payload.token, payload.new_password);
      try {
        await signOut(auth);
      } catch {
        // Ignore signOut errors during post-reset cleanup
      }
      setUser(null);
      return {
        success: true,
        statusCode: 200,
        data: { message: "Password has been reset successfully." },
      };
    } catch (err: any) {
      return {
        success: false,
        statusCode: 400,
        error: err?.message || "Failed to reset password. The link may have expired or was already used.",
      };
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        login,
        register,
        logout,
        forgotPassword,
        resetPassword,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
};
