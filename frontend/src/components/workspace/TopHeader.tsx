import React from "react";
import { useAuth } from "../../context/AuthContext";

interface TopHeaderProps {
  breadcrumbTitle?: string;
  onOpenSearch: () => void;
  onOpenMobileMenu: () => void;
}

export const TopHeader: React.FC<TopHeaderProps> = ({
  breadcrumbTitle = "Overview",
  onOpenSearch,
  onOpenMobileMenu,
}) => {
  const { user } = useAuth();
  const userInitial = user?.email ? user.email.charAt(0).toUpperCase() : "U";

  return (
    <header className="fixed top-0 left-0 md:left-[250px] right-0 h-14 bg-background/80 backdrop-blur-xl z-30 flex items-center justify-between px-4 md:px-space-xl border-b border-[#30323D]/30 shadow-[0_1px_8px_rgba(0,0,0,0.04)]">
      {/* Left: Mobile Menu + Breadcrumb */}
      <div className="flex items-center gap-space-xs text-on-surface-variant text-[13px]">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="md:hidden p-1.5 mr-1 rounded-lg hover:bg-surface-container text-on-surface-variant hover:text-on-surface"
          aria-label="Open navigation menu"
        >
          <span className="material-symbols-outlined text-[20px]">menu</span>
        </button>
        <span className="font-medium hover:text-on-surface cursor-pointer transition-colors hidden sm:inline">
          Platform
        </span>
        <span className="material-symbols-outlined text-[14px] hidden sm:inline">chevron_right</span>
        <span className="text-on-surface font-semibold">{breadcrumbTitle}</span>
      </div>

      {/* Right Actions */}
      <div className="flex items-center gap-space-sm">
        {/* Global Search Button */}
        <button
          type="button"
          onClick={onOpenSearch}
          aria-label="Search tasks and conversations (Ctrl+K)"
          className="flex items-center gap-space-xs px-space-sm py-1.5 bg-surface-container-low border border-[#30323D]/40 rounded-lg text-on-surface-variant cursor-pointer hover:bg-surface-container hover:text-on-surface transition-colors"
        >
          <span className="material-symbols-outlined text-[16px]">search</span>
          <span className="text-[12px] font-medium hidden sm:inline">Search...</span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface-container border border-[#30323D]/60 text-on-surface-variant ml-space-xs hidden sm:inline">
            ⌘K
          </span>
        </button>

        {/* User Avatar */}
        <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-on-primary font-semibold text-[13px] shadow-sm">
          {userInitial}
        </div>
      </div>
    </header>
  );
};
