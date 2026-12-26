import type { CSSProperties, HTMLAttributes } from 'react';
import { cn } from '../../lib/utils';

export interface SkeletonProps extends HTMLAttributes<HTMLDivElement> {
  width?: number | string;
  height?: number | string;
  circle?: boolean;
  text?: boolean;
}

export function Skeleton({
  width,
  height,
  circle = false,
  text = false,
  className,
  style,
  ...rest
}: SkeletonProps) {
  const mergedStyle: CSSProperties = {
    ...(width !== undefined ? { width } : {}),
    ...(height !== undefined ? { height } : {}),
    ...style,
  };

  return (
    <div
      className={cn('skeleton', circle && 'skeleton--circle', text && 'skeleton--text', className)}
      style={mergedStyle}
      aria-hidden="true"
      {...rest}
    />
  );
}
