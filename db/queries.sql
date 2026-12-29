-- Tomorrow's schedule by technician. 'held' rows are not dispatched until a person confirms them.
SELECT t.name AS technician, s.slot, s.status, c.name AS customer, v.appliance, v.landmark, s.source, s.reason
FROM technicians t
LEFT JOIN schedule  s ON s.technician_id = t.id AND s.visit_date = CURRENT_DATE + 1
LEFT JOIN visits    v ON v.id = s.visit_id
LEFT JOIN customers c ON c.id = v.customer_id
ORDER BY t.name, s.slot;
