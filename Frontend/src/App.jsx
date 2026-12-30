import { Routes, Route, Navigate } from 'react-router-dom';
import { useAppContext } from './context/AppContext';
import Layout from './components/Layout';
import Landing from './pages/Landing';
import Home from './pages/Home';
import ProfilePanel from './pages/ProfilePanel';
import EvaluationDashboard from './pages/EvaluationDashboard';
import Login from './pages/Login';
import { Privacy, Terms } from './pages/Legal';
import TripPlanner from './pages/TripPlanner';
import SharedTrip from './pages/SharedTrip';
import HowItWorks from './pages/HowItWorks';

const AuthWrapper = ({ children }) => {
  const { profile, loading } = useAppContext();
  
  if (loading) return null;
  if (!profile) return <Navigate to="/login" replace />;
  
  return children;
};

function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login key="login" />} />
      <Route path="/signup" element={<Login key="signup" signUp />} />
      <Route path="/trip/:token" element={<SharedTrip />} />
      <Route path="/privacy" element={<Privacy />} />
      <Route path="/terms" element={<Terms />} />
      <Route path="/" element={<AuthWrapper><Layout /></AuthWrapper>}>
        <Route path="explore" element={<Home />} />
        <Route path="profile" element={<ProfilePanel />} />
        <Route path="plan" element={<TripPlanner />} />
        <Route path="how-it-works" element={<HowItWorks />} />
        <Route path="evaluate" element={<EvaluationDashboard />} />
      </Route>
    </Routes>
  );
}

export default App;