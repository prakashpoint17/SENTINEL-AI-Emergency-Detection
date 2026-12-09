# SENTINEL AI — Next Implementation Phase

## Refinement Goals
- Expand breadcrumbs to all inner pages
- Integrate toast notifications into key workflows
- Add camera zone/location filtering capabilities
- Add incident verification/mark-false-alarm workflow
- Improve responsive design for tablet/mobile

## Pages to Refine

### 1. Breadcrumbs Expansion
Current coverage (7 pages):
- ✅ Overview
- ✅ Incidents
- ✅ Reports
- ✅ AnalyticsReports
- ✅ CameraDetail
- ✅ ResponderWorkspace
- ✅ DetectionConfig

Target: Add breadcrumbs to remaining inner pages:
- IncidentDetail
- CameraManagement
- LiveMonitoring
- Alerts
- AIModelManagement
- UsersRoles
- SystemHealth
- AuditLogs
- Settings
- Profile

### 2. Toast Notification Integration
Current state:
- ✅ ToastProvider in main.tsx
- ✅ Toast component with severity styling
- ✅ useToast hook

Target pages for toast integration:
- IncidentDetail: Ack/resolve/close actions
- Incidents: New incident creation, filter changes
- CameraDetail: Toggle enable/disable
- IncidentDetail: Verification actions
- ResponderWorkspace: Assignment updates

### 3. Camera Zone/Location Filtering
Current state:
- ❌ Not implemented

Target:
- Add zone filter to CameraManagement
- Add location filter to Incident list
- Add camera zone/zone browsing in CameraDetail

### 4. Incident Verification Workflow
Current state:
- ❌ Not implemented

Target:
- Verify incident action (status open → verified)
- Mark false alarm action
- Record actor and timestamp in audit

### 5. Responsive Design Improvements
Current state:
- ⚠️ Mostly desktop

Target:
- Horizontal scroll on tables for < 1024px
- Collapsible side panels
- Mobile-friendly incident detail view

## Implementation Plan

### Phase 1: Breadcrumbs + Toast Integration
- Add breadcrumbs to remaining 6 inner pages
- Integrate useToast into IncidentDetail, Incidents, CameraDetail
- Show success/error toasts on action completion

### Phase 2: Camera Filtering + Detection Config
- Add zone filter to CameraManagement UI
- Add location filter to Incident list
- Persist camera module configuration via backend

### Phase 3: Incident Verification Workflow
- Implement Verify incident action
- Implement Mark false alarm action
- Add audit entries for status changes

### Phase 4: Responsive + Polish
- Add horizontal scroll < 1024px
- Improve mobile incident detail
- Add collapsible panels where appropriate

## Test Requirements
After each phase:
- Run frontend typecheck
- Run production build (if possible)
- Run backend tests (123 passing)
- Run Ruff check
- Verify no regressions

## Risks & Mitigations
- **Risk**: Breaking existing functionality
  - **Mitigation**: Keep exact component signatures, run tests after each change
- **Risk**: UI inconsistencies
  - **Mitigation**: Follow existing design tokens, use established components
- **Risk**: Backend-end mismatch
  - **Mitigation**: Only use existing API endpoints, don't invent new ones

## Success Criteria
- Breadcrumbs on all 13 inner pages
- Toast notifications on 5 key pages
- Camera zone filtering UI present (connected to backend if available)
- Incident verification actions with audit entries
- No regressions in 123 backend tests