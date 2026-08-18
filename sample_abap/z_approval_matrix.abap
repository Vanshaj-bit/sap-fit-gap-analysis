*&---------------------------------------------------------------------*
*& Include Z_APPROVAL_MATRIX_LOGIC
*& Custom transaction (ZAPPROVE01): two-level sign-off workflow for
*& invoices over EUR 10,000, built outside standard release strategy.
*&---------------------------------------------------------------------*

DATA: gv_invoice_amt TYPE bseg-wrbtr,
      gv_approver_l1 TYPE string,
      gv_approver_l2 TYPE string,
      gv_status      TYPE char1.

FORM check_approval_needed USING p_amount.

  IF p_amount > 10000.
    " Hardcoded threshold, not configurable via standard release
    " strategy tables (CL01/CL02 classification not used here)
    PERFORM determine_approvers.
    PERFORM send_workflow_notification USING gv_approver_l1.
  ELSE.
    " Under threshold - auto-approved, no workflow triggered
    gv_status = 'A'.
  ENDIF.

ENDFORM.

FORM determine_approvers.
  " Approver lookup hardcoded against a custom Z-table (ZAPPR_MATRIX)
  " mapping cost center to two named approvers. No integration with
  " standard organizational management (HR org structure) at all.
  SELECT SINGLE approver_l1 approver_l2
    FROM zappr_matrix
    INTO (gv_approver_l1, gv_approver_l2)
    WHERE kostl = sy-uname.  " suspicious: keyed on username, not cost center properly
ENDFORM.

FORM send_workflow_notification USING p_approver.
  " Sends email directly via SO_NEW_DOCUMENT_ATT_SEND_API1
  " bypasses standard SAP Business Workflow engine entirely
ENDFORM.
