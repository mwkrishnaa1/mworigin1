import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { BackLink, EmptyState, ErrorNote, PageLoader, Pagination, StatusBadge, SuccessNote } from '../../components/ui'
import { api, queryString } from '../../lib/api'
import { formatDate, formatINR } from '../../lib/format'
import { useApi } from '../../lib/useApi'

interface CustomerPage<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}

interface CustomerRow {
  id: string
  name: string
  email: string
  phone: string
  account_status: string
  engagement_status: string
  created_at: string
  last_activity_at: string
  source: string
  city: string
  state: string
  enquiry_count: number
  order_count: number
  possible_duplicate_count: number
}

interface CustomerMetrics {
  total_customers: number
  new_today: number
  new_this_week: number
  new_this_month: number
  active_customers_30d: number
  inactive_customers_30d: number
  suspended_customers: number
  verified_customers: number | null
  verification_available: boolean
  total_enquiries: number
  open_leads: number
  converted_leads: number
  repeat_customers: number
  active_definition: string
  verified_definition: string
}

interface AdminStaff {
  id: string
  name: string
}

interface CustomerActivity {
  id: string
  activity_type: string
  summary: string
  details: string
  enquiry_id: string | null
  order_id: string | null
  assigned_admin_id: string | null
  assigned_admin_name: string
  actor_admin_id: string | null
  actor_admin_name: string
  due_at: string | null
  completed_at: string | null
  source: string
  created_at: string
}

interface CustomerEnquiry {
  id: string
  number: string
  seller_id: string
  seller_name: string
  status: string
  lead_status: string
  priority: string
  assigned_admin_id: string | null
  source: string
  message: string
  company_name: string
  delivery_city: string
  delivery_pincode: string
  target_price_paise: number | null
  needed_by: string | null
  created_at: string
  items: { product_id: string | null; product_name: string; quantity: number; unit: string }[]
  quotations: {
    id: string
    status: string
    total_paise: number
    created_at: string
    items: { description: string; quantity: number; total_paise: number }[]
  }[]
  messages: { sender_role: string; body: string; created_at: string }[]
  events: { event_type: string; from_status: string; to_status: string; actor_role: string; created_at: string }[]
}

interface CustomerOrder {
  id: string
  number: string
  seller_id: string
  website_id: string | null
  enquiry_id: string | null
  source: string
  status: string
  payment_status: string
  payment_method: string
  total_paise: number
  placed_at: string
  items: { product_id: string | null; product_name: string; quantity: number }[]
  events: { event_type: string; actor_role: string; created_at: string }[]
}

interface CustomerDetail {
  id: string
  name: string
  email: string
  phone: string
  role: string
  account_type: string
  account_status: string
  registered_at: string
  last_login_at: string | null
  last_activity_at: string
  city: string
  state: string
  email_verified: boolean | null
  phone_verified: boolean | null
  verification_available: boolean
  profile_photo: string
  consent_records: unknown[]
  assigned_admin_id: string | null
  enquiries: CustomerEnquiry[]
  orders: CustomerOrder[]
  activities: CustomerActivity[]
}

const LEAD_STATUSES = [
  'new',
  'contact_pending',
  'contacted',
  'interested',
  'quotation_received',
  'negotiation',
  'converted',
  'not_interested',
  'closed',
]
const PRIORITIES = ['low', 'normal', 'high', 'urgent']

function useCustomerFilters() {
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const [source, setSource] = useState('')
  const [city, setCity] = useState('')
  const [state, setState] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [page, setPage] = useState(1)
  const query = queryString({
    q,
    status,
    source,
    city,
    state,
    date_from: dateFrom,
    date_to: dateTo,
    page,
    page_size: 25,
  })
  const exportQuery = queryString({
    q,
    status,
    source,
    city,
    state,
    date_from: dateFrom,
    date_to: dateTo,
  })
  return {
    q, setQ, status, setStatus, source, setSource, city, setCity, state, setState,
    dateFrom, setDateFrom, dateTo, setDateTo, page, setPage, query, exportQuery,
  }
}

function CustomerList() {
  const filters = useCustomerFilters()
  const list = useApi<CustomerPage<CustomerRow>>(`/admin/customers${filters.query}`, [filters.query])
  const metrics = useApi<CustomerMetrics>('/admin/customers/metrics')
  const [exportError, setExportError] = useState('')

  async function exportCsv() {
    setExportError('')
    try {
      await api.download(`/admin/customers/export.csv${filters.exportQuery}`, 'minuteway-customers.csv')
    } catch (reason) {
      setExportError(reason instanceof Error ? reason.message : 'Could not export customers.')
    }
  }

  if (list.loading && !list.data) return <PageLoader />
  return (
    <>
      <div className="page-head">
        <div><h1>Customer intelligence</h1><p>Canonical customer accounts linked to marketplace enquiries and seller-owned orders.</p></div>
        <button className="btn btn-secondary" type="button" onClick={() => void exportCsv()}>Export filtered CSV</button>
      </div>
      <ErrorNote message={list.error || metrics.error || exportError} />
      <div className="stat-grid mb-2">
        <div className="stat-card"><div className="label">Customers</div><div className="value">{metrics.data?.total_customers ?? 0}</div><div className="delta">{metrics.data?.new_today ?? 0} today · {metrics.data?.new_this_week ?? 0} this week · {metrics.data?.new_this_month ?? 0} this month</div></div>
        <div className="stat-card"><div className="label">Active · 30 days</div><div className="value">{metrics.data?.active_customers_30d ?? 0}</div><div className="delta">{metrics.data?.inactive_customers_30d ?? 0} inactive · 30 days</div></div>
        <div className="stat-card"><div className="label">Open leads</div><div className="value">{metrics.data?.open_leads ?? 0}</div><div className="delta">{metrics.data?.converted_leads ?? 0} marked converted</div></div>
        <div className="stat-card"><div className="label">Repeat customers</div><div className="value">{metrics.data?.repeat_customers ?? 0}</div><div className="delta">{metrics.data?.verified_customers ?? 'Not available'} verified</div></div>
      </div>
      <p className="small muted">{metrics.data?.active_definition} {metrics.data?.verified_definition}</p>
      <div className="card mb-2">
        <div className="grid-3">
          <label className="field">Search name, ID, email or mobile<input value={filters.q} onChange={(event) => { filters.setQ(event.target.value); filters.setPage(1) }} /></label>
          <label className="field">Account / activity status
            <select value={filters.status} onChange={(event) => { filters.setStatus(event.target.value); filters.setPage(1) }}>
              <option value="">All</option><option value="active">Active · 30 days</option><option value="inactive">Inactive · 30 days</option><option value="suspended">Suspended</option>
            </select>
          </label>
          <label className="field">Recorded source<input value={filters.source} onChange={(event) => { filters.setSource(event.target.value); filters.setPage(1) }} placeholder="e.g. web, website, integration" /></label>
          <label className="field">City<input value={filters.city} onChange={(event) => { filters.setCity(event.target.value); filters.setPage(1) }} /></label>
          <label className="field">State<input value={filters.state} onChange={(event) => { filters.setState(event.target.value); filters.setPage(1) }} /></label>
          <div className="grid-2">
            <label className="field">Registered from<input type="date" value={filters.dateFrom} onChange={(event) => { filters.setDateFrom(event.target.value); filters.setPage(1) }} /></label>
            <label className="field">Through<input type="date" value={filters.dateTo} onChange={(event) => { filters.setDateTo(event.target.value); filters.setPage(1) }} /></label>
          </div>
        </div>
      </div>
      {list.data?.items.length ? (
        <>
          <div className="table-wrap">
            <table className="studio-table">
              <thead><tr><th>Customer</th><th>Contact (masked)</th><th>Activity</th><th>Source</th><th>Enquiries / orders</th><th>Registered</th><th>Duplicate signal</th></tr></thead>
              <tbody>
                {list.data.items.map((customer) => (
                  <tr key={customer.id}>
                    <td><Link className="link" to={`/admin/customers/${customer.id}`}><strong>{customer.name || 'Unnamed customer'}</strong></Link><div className="small muted">{customer.id}</div></td>
                    <td>{customer.email}<div className="small muted">{customer.phone}</div></td>
                    <td><StatusBadge status={customer.account_status} /> <StatusBadge status={customer.engagement_status} /><div className="small muted">Last activity {formatDate(customer.last_activity_at)}</div></td>
                    <td>{customer.source === 'unknown' ? 'Unknown' : customer.source}{customer.city ? <div className="small muted">{customer.city}{customer.state ? `, ${customer.state}` : ''}</div> : null}</td>
                    <td>{customer.enquiry_count} enquiries<div className="small muted">{customer.order_count} canonical orders</div></td>
                    <td>{formatDate(customer.created_at)}</td>
                    <td>{customer.possible_duplicate_count ? <span className="badge badge-amber">{customer.possible_duplicate_count} same-phone match(es)</span> : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={list.data.page} pages={list.data.pages} onChange={filters.setPage} />
          <p className="small muted text-center">{list.data.total} customer records. Duplicate signals do not merge accounts.</p>
        </>
      ) : <EmptyState title="No customer records match these filters" />}
    </>
  )
}

function CustomerProfile({ customerId }: { customerId: string }) {
  const profile = useApi<CustomerDetail>(`/admin/customers/${customerId}`, [customerId])
  const staff = useApi<AdminStaff[]>('/admin/staff')
  const [assignedAdminId, setAssignedAdminId] = useState<string | undefined>(undefined)
  const [activityType, setActivityType] = useState<'note' | 'follow_up' | 'call_outcome' | 'customer_response'>('note')
  const [summary, setSummary] = useState('')
  const [details, setDetails] = useState('')
  const [dueAt, setDueAt] = useState('')
  const [activityAssignee, setActivityAssignee] = useState('')
  const [leadDrafts, setLeadDrafts] = useState<Record<string, { lead_status: string; priority: string; assigned_admin_id: string }>>({})
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editProfile, setEditProfile] = useState<{ name: string; phone: string; is_active: boolean } | null>(null)
  const customer = profile.data

  async function submitActivity(event: React.FormEvent) {
    event.preventDefault()
    if (!customer || !summary.trim()) return
    setBusy('activity')
    setError('')
    setNotice('')
    try {
      await api.post(`/admin/customers/${customer.id}/activities`, {
        activity_type: activityType,
        summary: summary.trim(),
        details: details.trim(),
        assigned_admin_id: activityAssignee || null,
        due_at: activityType === 'follow_up' && dueAt ? new Date(dueAt).toISOString() : null,
      })
      setSummary('')
      setDetails('')
      setDueAt('')
      await profile.reload()
      setNotice(activityType === 'follow_up' ? 'Manual follow-up recorded.' : 'Customer activity recorded.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not record customer activity.')
    } finally {
      setBusy('')
    }
  }

  async function saveCustomerProfile() {
    if (!customer || !editProfile) return
    setBusy('profile')
    setError('')
    setNotice('')
    try {
      await api.patch(`/admin/customers/${customer.id}`, editProfile)
      await profile.reload()
      setEditProfile(null)
      setNotice('Customer profile updated and audited.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not update customer profile.')
    } finally {
      setBusy('')
    }
  }

  async function assignCustomer() {
    if (!customer) return
    setBusy('assign')
    setError('')
    setNotice('')
    try {
      await api.post(`/admin/customers/${customer.id}/assign`, { assigned_admin_id: assignedAdminId || null })
      await profile.reload()
      setNotice('Customer assignment updated.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not update assignment.')
    } finally {
      setBusy('')
    }
  }

  async function saveLead(enquiry: CustomerEnquiry) {
    const draft = leadDrafts[enquiry.id]
    if (!draft) return
    setBusy(enquiry.id)
    setError('')
    setNotice('')
    try {
      await api.patch(`/admin/enquiries/${enquiry.id}/lead`, {
        lead_status: draft.lead_status,
        priority: draft.priority,
        assigned_admin_id: draft.assigned_admin_id || null,
      })
      await profile.reload()
      setNotice(`Lead ${enquiry.number} updated.`)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not update lead.')
    } finally {
      setBusy('')
    }
  }

  async function completeFollowUp(activity: CustomerActivity) {
    setBusy(activity.id)
    setError('')
    try {
      await api.patch(`/admin/customer-activities/${activity.id}/complete`, {})
      await profile.reload()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not complete follow-up.')
    } finally {
      setBusy('')
    }
  }

  if (profile.loading && !customer) return <PageLoader />
  if (!customer) return <><BackLink to="/admin/customers">Customer database</BackLink><ErrorNote message={profile.error} /></>

  return (
    <>
      <BackLink to="/admin/customers">Customer database</BackLink>
      <div className="page-head mt-1"><div><h1>{customer.name || 'Customer profile'}</h1><p>Customer ID {customer.id} · registered {formatDate(customer.registered_at)}</p></div><StatusBadge status={customer.account_status} /></div>
      <ErrorNote message={profile.error || staff.error || error} />
      <SuccessNote message={notice} />
      <div className="grid-2 mb-2">
        <section className="card">
          <h2>Overview and personal details</h2>
          {(() => {
            const values = editProfile ?? {
              name: customer.name,
              phone: customer.phone,
              is_active: customer.account_status === 'active',
            }
            return (
              <div className="stack">
                <label className="field">Full name<input value={values.name} onChange={(event) => setEditProfile({ ...values, name: event.target.value })} /></label>
                <label className="field">Mobile<input value={values.phone} onChange={(event) => setEditProfile({ ...values, phone: event.target.value })} /></label>
                <label className="field">Account status<select value={values.is_active ? 'active' : 'suspended'} onChange={(event) => setEditProfile({ ...values, is_active: event.target.value === 'active' })}><option value="active">Active</option><option value="suspended">Suspended</option></select></label>
                <button className="btn btn-secondary" type="button" disabled={busy === 'profile'} onClick={() => void saveCustomerProfile()}>{busy === 'profile' ? 'Saving…' : 'Save customer profile'}</button>
              </div>
            )
          })()}
          <dl className="definition-list">
            <dt>Email</dt><dd>{customer.email || 'Not provided'}</dd>
            <dt>Mobile</dt><dd>{customer.phone || 'Not provided'}</dd>
            <dt>Account type</dt><dd>{customer.account_type}</dd>
            <dt>Location from recorded orders/enquiries</dt><dd>{[customer.city, customer.state].filter(Boolean).join(', ') || 'Not recorded'}</dd>
            <dt>Business name</dt><dd>{customer.enquiries.find((enquiry) => enquiry.company_name)?.company_name || 'Not recorded'}</dd>
            <dt>Last login</dt><dd>{customer.last_login_at ? formatDate(customer.last_login_at) : 'No login recorded'}</dd>
            <dt>Last activity</dt><dd>{formatDate(customer.last_activity_at)}</dd>
            <dt>Email / mobile verified</dt><dd>{customer.verification_available ? `${customer.email_verified ? 'Email verified' : 'Email unverified'} · ${customer.phone_verified ? 'mobile verified' : 'mobile unverified'}` : 'Verification is not available in the current account model.'}</dd>
            <dt>Consent records</dt><dd>{customer.consent_records.length ? 'See records' : 'No customer analytics consent record is available.'}</dd>
          </dl>
          <label className="field mt-1">Assigned admin
            <select value={assignedAdminId ?? customer.assigned_admin_id ?? ''} onChange={(event) => setAssignedAdminId(event.target.value)}>
              <option value="">Unassigned</option>
              {(staff.data ?? []).map((person) => <option key={person.id} value={person.id}>{person.name}</option>)}
            </select>
          </label>
          <button className="btn btn-secondary mt-1" type="button" disabled={busy === 'assign'} onClick={() => void assignCustomer()}>{busy === 'assign' ? 'Saving…' : 'Save assignment'}</button>
        </section>
        <section className="card">
          <h2>Record follow-up or manual activity</h2>
          <form className="stack" onSubmit={submitActivity}>
            <label className="field">Activity type<select value={activityType} onChange={(event) => setActivityType(event.target.value as typeof activityType)}><option value="note">Admin note</option><option value="follow_up">Follow-up reminder</option><option value="call_outcome">Manual call outcome</option><option value="customer_response">Customer response record</option></select></label>
            <label className="field">Summary<input required value={summary} onChange={(event) => setSummary(event.target.value)} maxLength={200} /></label>
            <label className="field">Details<textarea value={details} onChange={(event) => setDetails(event.target.value)} maxLength={4000} /></label>
            {activityType === 'follow_up' ? <label className="field">Due at<input required type="datetime-local" value={dueAt} onChange={(event) => setDueAt(event.target.value)} /></label> : null}
            {activityType === 'follow_up' ? <label className="field">Assigned admin<select value={activityAssignee} onChange={(event) => setActivityAssignee(event.target.value)}><option value="">Unassigned</option>{(staff.data ?? []).map((person) => <option key={person.id} value={person.id}>{person.name}</option>)}</select></label> : null}
            <button className="btn btn-primary" disabled={busy === 'activity'}>{busy === 'activity' ? 'Saving…' : 'Record activity'}</button>
            <p className="small muted">Records are manual notes only; this does not place calls or send SMS/WhatsApp.</p>
          </form>
        </section>
      </div>

      <section className="card mb-2">
        <h2>Enquiries, interested products, seller responses and quotations</h2>
        {customer.enquiries.length ? (
          <div className="stack">
            {customer.enquiries.map((enquiry) => {
              const draft = leadDrafts[enquiry.id] ?? {
                lead_status: enquiry.lead_status,
                priority: enquiry.priority,
                assigned_admin_id: enquiry.assigned_admin_id ?? '',
              }
              return (
                <article className="card card-nested" key={enquiry.id}>
                  <div className="row-between"><div><strong>{enquiry.number}</strong> · {enquiry.seller_name}<div className="small muted">{formatDate(enquiry.created_at)} · source: {enquiry.source || 'unknown'} · {[enquiry.delivery_city, enquiry.delivery_pincode].filter(Boolean).join(' ') || 'delivery location not recorded'}</div>{enquiry.target_price_paise !== null ? <div className="small muted">Budget indication: {formatINR(enquiry.target_price_paise)}</div> : null}{enquiry.needed_by ? <div className="small muted">Needed by {formatDate(enquiry.needed_by)}</div> : null}</div><StatusBadge status={enquiry.status} /></div>
                  {enquiry.items.length ? <ul className="small">{enquiry.items.map((item, index) => <li key={`${item.product_id ?? item.product_name}-${index}`}>{item.product_name} · {item.quantity} {item.unit}</li>)}</ul> : null}
                  {enquiry.message ? <p className="small">{enquiry.message}</p> : null}
                  <div className="grid-3">
                    <label className="field">Lead status<select value={draft.lead_status} onChange={(event) => setLeadDrafts((current) => ({ ...current, [enquiry.id]: { ...draft, lead_status: event.target.value } }))}>{LEAD_STATUSES.map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
                    <label className="field">Priority<select value={draft.priority} onChange={(event) => setLeadDrafts((current) => ({ ...current, [enquiry.id]: { ...draft, priority: event.target.value } }))}>{PRIORITIES.map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
                    <label className="field">Assigned admin<select value={draft.assigned_admin_id} onChange={(event) => setLeadDrafts((current) => ({ ...current, [enquiry.id]: { ...draft, assigned_admin_id: event.target.value } }))}><option value="">Unassigned</option>{(staff.data ?? []).map((person) => <option key={person.id} value={person.id}>{person.name}</option>)}</select></label>
                  </div>
                  <p className="small muted">Currently assigned to {staff.data?.find((person) => person.id === enquiry.assigned_admin_id)?.name ?? 'no admin'}.</p>
                  <button className="btn btn-secondary btn-sm mt-1" type="button" disabled={busy === enquiry.id} onClick={() => void saveLead(enquiry)}>{busy === enquiry.id ? 'Saving…' : 'Save lead changes'}</button>
                  {enquiry.quotations.map((quote) => (
                    <div className="small mt-1" key={quote.id}>
                      <strong>Quotation</strong> · {quote.status} · {formatINR(quote.total_paise)} · {formatDate(quote.created_at)}
                      {quote.items.length ? <ul>{quote.items.map((item, index) => <li key={`${quote.id}-item-${index}`}>{item.description} · {item.quantity} · {formatINR(item.total_paise)}</li>)}</ul> : null}
                    </div>
                  ))}
                  {enquiry.messages.map((message, index) => <div className="small muted mt-1" key={`${enquiry.id}-message-${index}`}>{message.sender_role}: {message.body} · {formatDate(message.created_at)}</div>)}
                  {enquiry.events.map((event, index) => <div className="small muted" key={`${enquiry.id}-event-${index}`}>{event.event_type}: {event.from_status || '—'} → {event.to_status || '—'} · {formatDate(event.created_at)}</div>)}
                  <div className="mt-1">
                    <strong className="small">Lead status and assignment history</strong>
                    {customer.activities.filter((activity) => activity.enquiry_id === enquiry.id && ['lead_status_changed', 'lead_priority_changed', 'assignment'].includes(activity.activity_type)).map((activity) => (
                      <div className="small muted" key={activity.id}>
                        {activity.summary}: {activity.details} · {formatDate(activity.created_at)}
                        {activity.actor_admin_name ? ` · by ${activity.actor_admin_name}` : ''}
                      </div>
                    ))}
                  </div>
                </article>
              )
            })}
          </div>
        ) : <EmptyState title="No marketplace enquiries linked to this account" />}
      </section>

      <section className="card mb-2">
        <h2>Orders and recorded payment state</h2>
        {customer.orders.length ? customer.orders.map((order) => (
          <article className="card card-nested mb-1" key={order.id}>
            <div className="row-between"><strong>{order.number}</strong><StatusBadge status={order.status} /></div>
            <div className="small muted">{formatDate(order.placed_at)} · source: {order.source} · {order.items.map((item) => `${item.product_name} × ${item.quantity}`).join(', ')}</div>
            <p className="small">Order value {formatINR(order.total_paise)} · recorded payment status: {order.payment_status} ({order.payment_method}). Payment provider verification is not implied.</p>
            {order.events.map((event, index) => <div className="small muted" key={`${order.id}-event-${index}`}>{event.event_type} · {event.actor_role} · {formatDate(event.created_at)}</div>)}
          </article>
        )) : <EmptyState title="No orders linked by canonical customer ID" description="Guest orders are not merged by email alone." />}
      </section>

      <section className="card">
        <h2>Chronological activity and follow-ups</h2>
        {customer.activities.length ? customer.activities.map((activity) => (
          <div className="row-between" style={{ borderBottom: '1px solid #eee', padding: '0.8rem 0' }} key={activity.id}>
            <div><strong>{activity.summary}</strong><div className="small muted">{activity.activity_type.replaceAll('_', ' ')} · {activity.source} · {formatDate(activity.created_at)}{activity.actor_admin_name ? ` · recorded by ${activity.actor_admin_name}` : ''}{activity.assigned_admin_name ? ` · assigned to ${activity.assigned_admin_name}` : ''}</div>{activity.details ? <div className="small">{activity.details}</div> : null}{activity.due_at ? <div className="small muted">Due {formatDate(activity.due_at)}{activity.completed_at ? ` · completed ${formatDate(activity.completed_at)}` : ''}</div> : null}</div>
            {activity.activity_type === 'follow_up' && !activity.completed_at ? <button className="btn btn-ghost btn-sm" disabled={busy === activity.id} onClick={() => void completeFollowUp(activity)}>Complete</button> : null}
          </div>
        )) : <EmptyState title="No admin activity has been recorded" />}
      </section>
    </>
  )
}

export default function AdminCustomers() {
  const { customerId } = useParams<{ customerId: string }>()
  return customerId ? <CustomerProfile customerId={customerId} /> : <CustomerList />
}
