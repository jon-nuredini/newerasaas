import type { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement>;

function IconBase({ children, ...props }: IconProps) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      {...props}
    >
      {children}
    </svg>
  );
}

export const ChevronIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="m5.5 7.75 4.5 4.5 4.5-4.5" strokeWidth="1.45" />
  </IconBase>
);

export const PlusIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="M10 4.25v11.5M4.25 10h11.5" strokeWidth="1.45" />
  </IconBase>
);

export const HomeIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="m3.6 9.1 6.4-5.35 6.4 5.35v6.2a1 1 0 0 1-1 1h-3.2v-4.2H7.8v4.2H4.6a1 1 0 0 1-1-1V9.1Z" strokeWidth="1.35" />
  </IconBase>
);

export const SettingsIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="M8.15 3.1h3.7l.55 1.8c.45.17.87.42 1.25.73l1.8-.53 1.85 3.2-1.24 1.4v.6l1.24 1.4-1.85 3.2-1.8-.53c-.38.31-.8.56-1.25.73l-.55 1.8h-3.7l-.55-1.8a5.4 5.4 0 0 1-1.25-.73l-1.8.53-1.85-3.2 1.24-1.4v-.6l-1.24-1.4L4.55 5.1l1.8.53c.38-.31.8-.56 1.25-.73l.55-1.8Z" strokeWidth="1.15" />
    <circle cx="10" cy="10" r="2.15" strokeWidth="1.25" />
  </IconBase>
);

export const PanelIcon = (props: IconProps) => (
  <IconBase {...props}>
    <rect x="2.75" y="3.25" width="14.5" height="13.5" rx="2" strokeWidth="1.3" />
    <path d="M7.45 3.6v12.8" strokeWidth="1.3" />
  </IconBase>
);

export const PaperclipIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="m7.25 10.65 5.5-5.5a2.4 2.4 0 0 1 3.4 3.4l-6.7 6.7a4 4 0 0 1-5.65-5.65l6.1-6.1" strokeWidth="1.4" />
  </IconBase>
);

export const ModelIcon = (props: IconProps) => (
  <IconBase {...props}>
    <rect x="5" y="5" width="10" height="10" rx="2" strokeWidth="1.25" />
    <path d="M8 2.8v2M12 2.8v2M8 15.2v2M12 15.2v2M2.8 8h2M2.8 12h2M15.2 8h2M15.2 12h2" strokeWidth="1.25" />
    <path d="M8 8h4v4H8z" strokeWidth="1.1" />
  </IconBase>
);

export const ArrowUpIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="M10 15.6V4.8m0 0L5.9 8.9M10 4.8l4.1 4.1" strokeWidth="1.55" />
  </IconBase>
);

export const SunIcon = (props: IconProps) => (
  <IconBase {...props}>
    <circle cx="10" cy="10" r="3.15" strokeWidth="1.35" />
    <path d="M10 2.25v1.35m0 12.8v1.35m7.75-7.75H16.4m-12.8 0H2.25m13.23-5.48-.96.96M5.48 14.52l-.96.96m10.96 0-.96-.96M5.48 5.48l-.96-.96" strokeWidth="1.35" />
  </IconBase>
);

export const MoonIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="M15.55 12.55A6.55 6.55 0 0 1 7.45 4.45a6.6 6.6 0 1 0 8.1 8.1Z" strokeWidth="1.35" />
  </IconBase>
);

export const MonitorIcon = (props: IconProps) => (
  <IconBase {...props}>
    <rect x="2.4" y="3.1" width="15.2" height="10.4" rx="1.8" strokeWidth="1.3" />
    <path d="M7 16.8h6M10 13.8v3" strokeWidth="1.3" />
  </IconBase>
);

export const CheckIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="m4.5 10.2 3.55 3.55 7.45-7.5" strokeWidth="1.55" />
  </IconBase>
);

export const CloseIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="m5.25 5.25 9.5 9.5m0-9.5-9.5 9.5" strokeWidth="1.45" />
  </IconBase>
);

export const WindowMinimizeIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="M5.5 10.5h9" strokeWidth="1.3" />
  </IconBase>
);

export const WindowMaximizeIcon = (props: IconProps) => (
  <IconBase {...props}>
    <rect x="5.25" y="5.25" width="9.5" height="9.5" rx=".7" strokeWidth="1.2" />
  </IconBase>
);

export const WindowRestoreIcon = (props: IconProps) => (
  <IconBase {...props}>
    <path d="M7.25 6.5V4.9c0-.55.45-1 1-1h7.15c.55 0 1 .45 1 1v7.15c0 .55-.45 1-1 1h-1.5" strokeWidth="1.2" />
    <rect x="3.6" y="7.2" width="9.6" height="9.2" rx=".7" strokeWidth="1.2" />
  </IconBase>
);
