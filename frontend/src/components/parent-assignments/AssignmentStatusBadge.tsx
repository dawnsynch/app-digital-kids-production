import type { AssignmentStatus } from '../../api/types'
import { assignmentStatusLabel } from '../../assignments/assignment'

export default function AssignmentStatusBadge({ status }: { status: AssignmentStatus }) {
  return <span className={`assignment-status assignment-status--${status}`}>{assignmentStatusLabel(status)}</span>
}
