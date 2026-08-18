*&---------------------------------------------------------------------*
*& Report Z_REBATE_ACCRUAL_CALC
*& Custom program: calculates vendor rebate accruals based on
*& cumulative quarterly purchase volume and posts to a separate GL account.
*& Author: unknown (legacy, no documentation found)
*&---------------------------------------------------------------------*
REPORT z_rebate_accrual_calc.

TABLES: ekko, ekpo, lfa1.

DATA: gt_vendors     TYPE TABLE OF lfa1,
      gt_po_items    TYPE TABLE OF ekpo,
      gv_cum_volume  TYPE p DECIMALS 2,
      gv_rebate_rate TYPE p DECIMALS 4,
      gv_rebate_amt  TYPE p DECIMALS 2.

START-OF-SELECTION.

  SELECT * FROM lfa1 INTO TABLE gt_vendors
    WHERE ktokk = 'KEY '.  " custom vendor account group for key suppliers

  LOOP AT gt_vendors INTO DATA(ls_vendor).

    SELECT * FROM ekpo INTO TABLE gt_po_items
      WHERE lifnr = ls_vendor-lifnr
        AND aedat GE sy-datum(4) && '0101'.

    CLEAR gv_cum_volume.
    LOOP AT gt_po_items INTO DATA(ls_item).
      gv_cum_volume = gv_cum_volume + ( ls_item-netpr * ls_item-menge ).
    ENDLOOP.

    " Tiered rebate logic - thresholds and rates hardcoded, not configurable
    IF gv_cum_volume > 500000.
      gv_rebate_rate = '0.03'.
    ELSEIF gv_cum_volume > 250000.
      gv_rebate_rate = '0.02'.
    ELSEIF gv_cum_volume > 100000.
      gv_rebate_rate = '0.01'.
    ELSE.
      gv_rebate_rate = '0.00'.
    ENDIF.

    gv_rebate_amt = gv_cum_volume * gv_rebate_rate.

    " Manual posting to custom GL account via BAPI, bypassing standard
    " condition/settlement management functionality
    PERFORM post_rebate_accrual USING ls_vendor-lifnr gv_rebate_amt.

  ENDLOOP.

FORM post_rebate_accrual USING p_lifnr p_amount.
  " Custom posting logic - calls BAPI_ACC_DOCUMENT_POST directly
  " with hardcoded GL account 419100 (Rebate Accrual - Trade)
ENDFORM.
