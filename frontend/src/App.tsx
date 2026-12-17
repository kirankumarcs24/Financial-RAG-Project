import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { HomePage } from './pages/HomePage';
import { AskPage } from './pages/AskPage';
import { DocumentLibraryPage } from './pages/DocumentLibraryPage';
import { AboutPage } from './pages/AboutPage';
import { CompanyAnalysisPage } from './pages/CompanyAnalysisPage';
import { InsuranceAnalysisPage } from './pages/InsuranceAnalysisPage';
import { SourceManagerPage } from './pages/SourceManagerPage';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage initialSection="home" />} />
        <Route path="/ask" element={<AskPage />} />
        <Route path="/library" element={<DocumentLibraryPage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/company" element={<CompanyAnalysisPage />} />
        <Route path="/insurance" element={<InsuranceAnalysisPage />} />
        <Route path="/admin/sources" element={<SourceManagerPage />} />
        <Route path="/how-it-works" element={<Navigate to="/#about" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
