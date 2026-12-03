-- =============================================================================
-- 003 · Stock de materiales calculado a partir de las recepciones
-- =============================================================================
-- Antes: registrar una recepcion no modificaba materials.stock_quantity.
-- Ahora: un trigger mantiene el stock al insertar, editar o eliminar recepciones
--        (en la misma transaccion), y se recalcula el stock existente.
--
-- Nota: el CHECK (stock_quantity >= 0) de materials sigue vigente. Si editar o
--       eliminar una recepcion dejara el stock en negativo, la operacion falla.
--
-- Rollback:
--   DROP TRIGGER IF EXISTS trg_supplier_receipts_stock ON public.supplier_receipts;
--   DROP FUNCTION IF EXISTS public.fn_supplier_receipts_stock();
-- =============================================================================

CREATE OR REPLACE FUNCTION public.fn_supplier_receipts_stock()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        UPDATE public.materials
           SET stock_quantity = stock_quantity - OLD.quantity_received
         WHERE material_id = OLD.material_id;
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        UPDATE public.materials
           SET stock_quantity = stock_quantity + NEW.quantity_received
         WHERE material_id = NEW.material_id;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_supplier_receipts_stock ON public.supplier_receipts;
CREATE TRIGGER trg_supplier_receipts_stock
    AFTER INSERT OR DELETE OR UPDATE OF material_id, quantity_received
    ON public.supplier_receipts
    FOR EACH ROW EXECUTE FUNCTION public.fn_supplier_receipts_stock();

-- Recalcular el stock actual con las recepciones registradas
UPDATE public.materials m
   SET stock_quantity = COALESCE(
         (SELECT SUM(r.quantity_received) FROM public.supplier_receipts r WHERE r.material_id = m.material_id), 0);
