{
  "schema_version": "1.0",
 
  "document_information": {
    "document_type": null,
    "document_subtype": null,
    "document_number": null,
    "document_date": null,
    "invoice_number": null,
    "invoice_date": null,
    "po_number": null,
    "po_date": null,
    "credit_note_number": null,
    "debit_note_number": null,
    "revision_number": null,
    "document_status": null,
    "currency": null,
    "language": null
  },
 
  "supplier_information": {
    "supplier_name": null,
    "supplier_id": null,
    "supplier_code": null,
    "gstin": null,
    "pan": null,
    "vat_id": null,
    "other_tax_ids": [],
    "registration_number": null,
    "address": {
      "address_line_1": null,
      "address_line_2": null,
      "city": null,
      "state": null,
      "postal_code": null,
      "country": null,
      "country_code": null
    },
    "contact_person": null,
    "phone": null,
    "email": null,
    "website": null,
    "remit_to_address": null,
    "bank_accounts": [
      {
        "account_holder_name": null,
        "bank_name": null,
        "bank_branch": null,
        "account_number": null,
        "account_type": null,
        "ifsc_code": null,
        "swift_code": null,
        "iban": null,
        "upi_id": null
      }
    ]
  },
 
  "buyer_information": {
    "buyer_name": null,
    "buyer_id": null,
    "buyer_code": null,
    "gstin": null,
    "pan": null,
    "vat_id": null,
    "other_tax_ids": [],
    "registration_number": null,
    "address": {
      "address_line_1": null,
      "address_line_2": null,
      "city": null,
      "state": null,
      "postal_code": null,
      "country": null,
      "country_code": null
    },
    "bill_to_address": null,
    "ship_to_address": null,
    "contact_person": null,
    "phone": null,
    "email": null
  },
 
  "line_item_information": [
    {
      "line_number": null,
      "buyer_item_code": null,
      "supplier_item_code": null,
      "product_code": null,
      "description": null,
      "manufacturer": null,
      "gtin": null,
      "hsn_sac_code": null,
      "unspsc_code": null,
      "quantity": null,
      "quantity_type": null,
      "uom": null,
      "unit_price": null,
      "price_basis_quantity": null,
      "price_basis_uom": null,
      "gross_amount": null,
      "discounts": [
        {
          "discount_type": null,
          "discount_rate": null,
          "discount_amount": null,
          "description": null
        }
      ],
      "charges": [
        {
          "charge_type": null,
          "charge_amount": null,
          "description": null
        }
      ],
      "taxes": [
        {
          "tax_type": null,
          "tax_rate": null,
          "taxable_amount": null,
          "tax_amount": null
        }
      ],
      "line_net_amount": null,
      "line_tax_amount": null,
      "line_gross_amount": null,
      "service_period_start": null,
      "service_period_end": null,
      "delivery_schedule": [
        {
          "quantity": null,
          "uom": null,
          "delivery_date": null,
          "delivery_location": null
        }
      ],
      "po_line_number": null,
      "goods_receipt_line_number": null
    }
  ],
 
  "financial_information": {
    "subtotal": null,
    "line_extension_total": null,
    "discount_total": null,
    "freight_charges": null,
    "shipping_charges": null,
    "handling_charges": null,
    "insurance_charges": null,
    "other_charges": null,
    "taxable_total": null,
    "total_tax_amount": null,
    "total_including_tax": null,
    "rounding_amount": null,
    "grand_total": null,
    "prepaid_amount": null,
    "amount_paid": null,
    "balance_due": null,
    "order_total": null,
    "currency": null
  },
 
  "tax_information": {
    "taxable_amount": null,
    "total_tax_amount": null,
    "tax_components": [
      {
        "tax_type": null,
        "tax_name": null,
        "tax_code": null,
        "tax_rate": null,
        "taxable_amount": null,
        "tax_amount": null,
        "tax_jurisdiction": null,
        "exemption_reason": null
      }
    ],
    "withholding_tax_components": [
      {
        "tax_type": null,
        "tax_rate": null,
        "tax_amount": null
      }
    ],
    "place_of_supply": null,
    "reverse_charge_applicable": null,
    "tax_point_date": null,
    "e_invoice": {
      "irn": null,
      "acknowledgement_number": null,
      "acknowledgement_date": null,
      "qr_code_data": null
    },
    "e_way_bill": {
      "eway_bill_number": null,
      "eway_bill_date": null
    }
  },
 
  "payment_information": {
    "payment_terms": null,
    "payment_due_date": null,
    "payment_method": null,
    "payment_status": null,
    "payment_reference": null,
    "payment_instructions": null,
    "early_payment_discount": null,
    "late_payment_penalty": null,
    "payment_schedule": [
      {
        "installment_number": null,
        "due_date": null,
        "amount": null,
        "currency": null
      }
    ],
    "payments_made": [
      {
        "payment_date": null,
        "payment_amount": null,
        "payment_method": null,
        "payment_reference": null
      }
    ]
  },
 
  "delivery_shipping_information": {
    "delivery_address": null,
    "requested_delivery_date": null,
    "expected_delivery_date": null,
    "actual_delivery_date": null,
    "delivery_terms": null,
    "incoterms": null,
    "shipping_method": null,
    "transporter_name": null,
    "carrier_name": null,
    "vehicle_number": null,
    "tracking_number": null,
    "shipment_reference": null,
    "bill_of_lading_number": null,
    "packing_slip_number": null,
    "shipping_marks": null,
    "delivery_instructions": null
  },
 
  "document_references": {
    "purchase_orders": [
      {
        "po_number": null,
        "po_date": null
      }
    ],
    "related_invoices": [
      {
        "invoice_number": null,
        "invoice_date": null,
        "relationship": null
      }
    ],
    "contract_references": [],
    "requisition_references": [],
    "quotation_references": [],
    "goods_receipt_references": [],
    "delivery_note_references": [],
    "shipment_references": []
  },
 
  "commercial_terms": {
    "warranty_terms": null,
    "cancellation_terms": null,
    "delivery_conditions": null,
    "order_validity": null,
    "special_instructions": null,
    "terms_and_conditions": null
  },
 
  "approval_information": {
    "approval_status": null,
    "authorized_person": null,
    "approved_by": null,
    "approval_date": null,
    "signatories": [
      {
        "name": null,
        "designation": null,
        "role": null,
        "signature_present": null
      }
    ],
    "stamp_or_seal_present": null
  },
 
  "extraction_metadata": {
    "document_id": null,
    "file_name": null,
    "file_type": null,
    "page_count": null,
    "extraction_timestamp": null,
    "extraction_engine": null,
    "overall_confidence": null,
    "review_status": null,
    "field_provenance": [
      {
        "field_path": null,
        "extracted_value": null,
        "normalized_value": null,
        "original_text": null,
        "confidence_score": null,
        "source_page": null,
        "bounding_box": {
          "x": null,
          "y": null,
          "width": null,
          "height": null
        },
        "extraction_method": null,
        "validation_status": null
      }
    ]
  }
}