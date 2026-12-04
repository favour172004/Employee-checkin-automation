"""Reusable pieces for the Heirs Technology daily check-in automation.

The package deliberately separates the three jobs:

* ``prepare_dispatch`` reads the Excel workbook and writes a local JSON file.
* ``record_dispatch`` stores the Teams chat/message IDs after n8n sends a message.
* ``record_response`` stores employee replies, with de-duplication.

Nothing in this package sends data to a third party. n8n (or the existing
``employee_service.py``) is responsible for any network call.
"""

__version__ = "1.0.0"
