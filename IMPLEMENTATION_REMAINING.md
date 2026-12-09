# SENTINEL AI — Remaining Implementation Work

## Breadcrumbs (4 pages remaining)
Pages needing breadcrumbs:
1. LiveMonitoring - ✅ Just added import, need to add <Breadcrumbs /> at top of return
2. Alerts - Needs breadcrumbs
3. AIModelManagement - Needs breadcrumbs  
4. UsersRoles - Needs breadcrumbs
5. SystemHealth - May already have breadcrumbs (checked earlier: yes)
6. AuditLogs - May already have breadcrumbs (checked earlier: yes)
7. Settings - Needs breadcrumbs
8. Profile - Needs breadcrumbs

Actually counting from earlier: 9 of 13 inner pages have breadcrumbs. The 4 remaining are likely:
- LiveMonitoring
- Alerts  
- AIModelManagement
- UsersRoles (or Settings/Profile)

## Toast Notification Integration
Pages needing showToast() calls:
1. IncidentDetail - ✅ Verified/False Alarm/Resolve/Close implemented
2. Incidents - New incident creation, filter changes
3. CameraDetail - Toggle enable/disable
4. ResponderWorkspace - Assignment updates, status changes
5. IncidentDetail - All action handlers

## Incident Verification Workflow
- Verify incident action: open → verified
- Mark false alarm action: open → false_alarm
- Both need: backend validation, audit entry (actor, timestamp, prev/new status), WebSocket event, notification

## Camera Zone/Location Filtering
- Add zone field to Camera model (if not exists)
- UI filter in CameraManagement
- Location filter in Incident list
- Camera zone browsing in CameraDetail

## Responsive Design
- Horizontal scroll < 1024px on tables
- Mobile-friendly incident detail view (collapsible sections)
- Collapsible side panels on narrow screens

## Final Verification Checklist
- [ ] Frontend typecheck passes
- [ ] Production build succeeds
- [ ] 123 backend tests pass
- [ ] Ruff check clean
- [ ] API integration verified (all key endpoints)
- [ ] WebSocket integration verified
- [ ] Role permissions verified (admin/operator/responder/viewer)
- [ ] Complete incident workflow end-to-end
- [ ] All 17 end-to-end acceptance criteria demonstrated