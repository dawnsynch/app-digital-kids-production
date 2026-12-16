import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './components/layout/AppLayout'
import BibleLearningPage from './pages/BibleLearningPage'
import BibleLessonPage from './pages/BibleLessonPage'
import ChooseSubjectsPage from './pages/ChooseSubjectsPage'
import CodingTechnologyPage from './pages/CodingTechnologyPage'
import HomePage from './pages/HomePage'
import LearnPage from './pages/LearnPage'
import MathematicsPage from './pages/MathematicsPage'
import PracticePage from './pages/PracticePage'
import AchievementsPage from './pages/AchievementsPage'
import HelpPage from './pages/HelpPage'
import ProfilePage from './pages/ProfilePage'
import ProgressPage from './pages/ProgressPage'
import SettingsPage from './pages/SettingsPage'
import ParentAuthLayout from './components/parent-auth/ParentAuthLayout'
import LearnerPinPage from './pages/LearnerPinPage'
import LearnerSignInPage from './pages/LearnerSignInPage'
import ParentGetStartedPage from './pages/ParentGetStartedPage'
import ParentRegisterPage from './pages/ParentRegisterPage'
import ParentSelectLearnerPage from './pages/ParentSelectLearnerPage'
import ParentSignInPage from './pages/ParentSignInPage'
import { AdminRoute, LearnerRoute, ParentRoute, PublicParentRoute } from './auth/AuthRoutes'
import AuthenticatedLearnerDashboardPage from './pages/AuthenticatedLearnerDashboardPage'
import PracticeQuestionPage from './pages/PracticeQuestionPage'
import ParentAssessmentsPage from './pages/ParentAssessmentsPage'
import ParentAssessmentDetailPage from './pages/ParentAssessmentDetailPage'
import ParentProgressPage from './pages/ParentProgressPage'
import ParentDashboardPage from './pages/ParentDashboardPage'
import ParentAssignmentsPage from './pages/ParentAssignmentsPage'
import ParentAssignmentFormPage from './pages/ParentAssignmentFormPage'
import ParentAssignmentDetailPage from './pages/ParentAssignmentDetailPage'
import LearnerAssignmentsPage from './pages/LearnerAssignmentsPage'
import LearnerAssignmentDetailPage from './pages/LearnerAssignmentDetailPage'
import LearningLessonPage from './pages/LearningLessonPage'
import LearningLibraryPage from './pages/LearningLibraryPage'
import ForgotPasswordPage from './pages/ForgotPasswordPage'
import ResetPasswordPage from './pages/ResetPasswordPage'
import ParentSecurityPage from './pages/ParentSecurityPage'
import ParentPrivacyPage from './pages/ParentPrivacyPage'
import ParentAIControlsPage from './pages/ParentAIControlsPage'
import ParentAIUsagePage from './pages/ParentAIUsagePage'
import AdminSignInPage from './pages/AdminSignInPage'
import AdminLayout from './components/admin/AdminLayout'
import {
  AdminAIUsagePage, AdminAuditPageView, AdminDashboardPage, AdminLearnersPage,
  AdminParentsPage, AdminSettingsPage, AdminSystemPage,
} from './pages/AdminPages'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/admin/sign-in" element={<AdminSignInPage />} />
        <Route element={<AdminRoute />}>
          <Route path="/admin" element={<AdminLayout />}>
            <Route index element={<AdminDashboardPage />} />
            <Route path="parents" element={<AdminParentsPage />} />
            <Route path="learners" element={<AdminLearnersPage />} />
            <Route path="ai-usage" element={<AdminAIUsagePage />} />
            <Route path="settings" element={<AdminSettingsPage />} />
            <Route path="audit" element={<AdminAuditPageView />} />
            <Route path="system" element={<AdminSystemPage />} />
          </Route>
        </Route>
        <Route path="/parent" element={<ParentAuthLayout />}>
          <Route index element={<Navigate to="get-started" replace />} />
          <Route element={<PublicParentRoute />}>
            <Route path="get-started" element={<ParentGetStartedPage />} />
            <Route path="register" element={<ParentRegisterPage />} />
            <Route path="sign-in" element={<ParentSignInPage />} />
            <Route path="forgot-password" element={<ForgotPasswordPage />} />
            <Route path="reset-password" element={<ResetPasswordPage />} />
          </Route>
          <Route element={<ParentRoute />}>
            <Route path="dashboard" element={<ParentDashboardPage />} />
            <Route path="select-learner" element={<ParentSelectLearnerPage />} />
            <Route path="assessments" element={<ParentAssessmentsPage />} />
            <Route path="assessments/:assessmentId" element={<ParentAssessmentDetailPage />} />
            <Route path="assignments" element={<ParentAssignmentsPage />} />
            <Route path="assignments/new" element={<ParentAssignmentFormPage />} />
            <Route path="assignments/:assignmentId" element={<ParentAssignmentDetailPage />} />
            <Route path="assignments/:assignmentId/edit" element={<ParentAssignmentFormPage />} />
            <Route path="progress" element={<ParentProgressPage />} />
            <Route path="security" element={<ParentSecurityPage />} />
            <Route path="privacy" element={<ParentPrivacyPage />} />
            <Route path="ai-controls" element={<ParentAIControlsPage />} />
            <Route path="ai-usage" element={<ParentAIUsagePage />} />
          </Route>
        </Route>
        <Route element={<ParentAuthLayout />}>
          <Route path="/learner/sign-in" element={<LearnerSignInPage />} />
          <Route path="/learner/pin" element={<LearnerPinPage />} />
        </Route>
        <Route element={<LearnerRoute />}>
          <Route element={<AppLayout />}>
            <Route path="/learner/dashboard" element={<AuthenticatedLearnerDashboardPage />} />
            <Route path="/learner/practice" element={<PracticePage />} />
            <Route path="/learner/practice/:assessmentId" element={<PracticeQuestionPage />} />
            <Route path="/learner/learn/:assessmentId" element={<LearningLessonPage />} />
            <Route path="/learner/my-learning" element={<LearningLibraryPage />} />
            <Route path="/learner/bible-learning" element={<BibleLearningPage />} />
            <Route path="/learner/bible/:assessmentId" element={<BibleLessonPage />} />
            <Route path="/learner/bible-learning/:assessmentId" element={<BibleLessonPage />} />
            <Route path="/learner/assignments" element={<LearnerAssignmentsPage />} />
            <Route path="/learner/assignments/:assignmentId" element={<LearnerAssignmentDetailPage />} />
            <Route path="/learner/subjects" element={<ChooseSubjectsPage />} />
            <Route path="/learner/subjects/mathematics" element={<MathematicsPage />} />
            <Route path="/learner/progress" element={<ProgressPage />} />
          </Route>
        </Route>
        <Route element={<AppLayout />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/learn" element={<LearnPage />} />
          <Route path="/practice" element={<PracticePage />} />
          <Route path="/subjects" element={<ChooseSubjectsPage />} />
          <Route path="/subjects/mathematics" element={<MathematicsPage />} />
          <Route path="/coding-technology" element={<CodingTechnologyPage />} />
          <Route path="/bible-learning" element={<BibleLearningPage />} />
          <Route path="/achievements" element={<AchievementsPage />} />
          <Route path="/progress" element={<Navigate to="/learner/progress" replace />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/help" element={<HelpPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
