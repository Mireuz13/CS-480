# PS-085 · Get Every Ticket One Customer Opened and Who Owns It (`agent_customer_tickets_and_owners`)

> **Modalidad:** `your agent` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Un gerente de cuentas solicita la lista completa de todos los tickets abiertos por un cliente junto al **dueño actual** de cada ticket. Los tickets están paginados, su historial de asignaciones muestra múltiples reasignaciones cronológicas y algunos tickets pueden seguir sin asignar (`unassigned`).

## Contrato Técnico
Implementa en `starter.py`:
- `collect_customer_ticket_owners(backend: SupportToolBackend, customer_email: str) -> list[TicketOwnership]`:
  1. Resuelve `customer` con `backend.find_customer_by_email(customer_email)` (`LookupError` si no existe).
  2. Recorre todas las páginas de `backend.list_tickets(customer.customer_id, page=...)`.
  3. Para cada ticket consulta `backend.get_assignment_history(ticket.ticket_id)` y toma la **asignación más reciente** por `assigned_at` (puede existir reasignación; si no hay historial o la última pone `agent_id=None`, queda `owner_id=None`, `owner_name="unassigned"`, `owner_email=None`).
  4. Resuelve el perfil del agente evitando consultas repetidas innecesarias si lo deseas y devuelve la lista ordenada determinísticamente por `(opened_at, ticket_id)`.
