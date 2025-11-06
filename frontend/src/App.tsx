import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import ChangeSummaryPage from './pages/ChangeSummaryPage';
import ReviewChangesPage from './pages/ReviewChangesPage';
import './App.css';

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<ChangeSummaryPage />} />
        <Route path="/review" element={<ReviewChangesPage />} />
      </Routes>
    </Router>
  );
}

export default App;
