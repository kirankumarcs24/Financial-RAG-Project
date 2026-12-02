import React from 'react';
import { Navigate } from 'react-router-dom';

/** Legacy route redirects cleanly to the main connected experience. */
export function HowItWorksPage() {
  return <Navigate to="/" replace />;
}
