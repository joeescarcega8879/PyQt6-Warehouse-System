-- =============================================================================
-- 004 · Las solicitudes de produccion aprobadas consumen stock
-- =============================================================================
-- A partir de esta version, aprobar una solicitud descuenta sus partidas del
-- stock de cada material (lo hace la aplicacion, en la misma transaccion que
-- cambia el estado: ProductionRequestModel.approve_request).
--
-- Esta migracion recalcula el stock existente con la misma regla:
--   stock = recepciones de proveedor - partidas de solicitudes APROBADAS
-- (se cuentan tambien las aprobadas desactivadas: desactivar solo oculta).
--
-- Si algun material quedara en negativo, el CHECK (stock_quantity >= 0) hace
-- fallar la migracion y no se modifica nada.
--
-- Rollback (volver a stock = solo recepciones):
--   UPDATE public.materials m SET stock_quantity = COALESCE(
--     (SELECT SUM(r.quantity_received) FROM public.supplier_receipts r WHERE r.material_id = m.material_id), 0);
-- =============================================================================

UPDATE public.materials m
   SET stock_quantity =
         COALESCE((SELECT SUM(r.quantity_received) FROM public.supplier_receipts r
                    WHERE r.material_id = m.material_id), 0)
       - COALESCE((SELECT SUM(i.quantity) FROM public.production_request_items i
                     JOIN public.production_requests p ON p.request_id = i.request_id
                    WHERE i.material_id = m.material_id AND p.status = 'APPROVED'), 0);
