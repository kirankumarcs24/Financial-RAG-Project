import React from 'react';
import { BrowserRouter, Route, Routes, ScrollRestoration } from 'react-router-dom';
import { Navbar } from './components/layout/Navbar';
import { Footer } from './components/layout/Footer';
import { HomePage } from './pages/HomePage';
import { AskPage } from './pages/AskPage';
import { DocumentLibraryPage } from './pages/DocumentLibraryPage';
import { HowItWorksPage } from './pages/HowItWorksPage';
import { AboutPage } from './pages/AboutPage';

function ScrollToTop() {
  // Scroll to top on every route change
  React.useEffect(() => {
    window.scrollTo(0, 0);
  });
  return null;
}

export default function App() {
  return (
    <BrowserRouter>
      <ScrollToTop />
      <div className="min-h-screen flex flex-col">
        <Navbar />
        <div className="flex-1">
          <Routes>
            <Route path="/"             element={<HomePage />} />
            <Route path="/ask"          element={<AskPage />} />
            <Route path="/library"      element={<DocumentLibraryPage />} />
            <Route path="/how-it-works" element={<HowItWorksPage />} />
            <Route path="/about"        element={<AboutPage />} />
            {/* 404 fallback */}
            <Route
              path="*"
              element={
                <main className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-20 text-center">
                  <h1 className="text-3xl font-semibold text-navy mb-3">Page Not Found</h1>
                  <p className="text-gray-500 mb-6">The page you are looking for does not exist.</p>
                  <a href="/" className="btn-primary">Return to Home</a>
                </main>
              }
            />
          </Routes>
        </div>
        <Footer />
      </div>
    </BrowserRouter>
  );
}
