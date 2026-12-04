import React from 'react';

interface LoadingSkeletonProps {
  lines?: number;
  heightClass?: string;
}

export const LoadingSkeleton: React.FC<LoadingSkeletonProps> = ({
  lines = 3,
  heightClass = 'h-24',
}) => (
  <div className="mv-glass space-y-3 rounded-xl p-4" aria-busy="true">
    <div className={`w-full animate-pulse rounded-lg bg-[rgba(220,228,223,0.08)] ${heightClass}`} />
    {Array.from({ length: lines }, (_, idx) => (
      <div
        key={idx}
        className="h-3 animate-pulse rounded bg-[rgba(220,228,223,0.07)]"
        style={{ width: `${90 - idx * 12}%` }}
      />
    ))}
  </div>
);
