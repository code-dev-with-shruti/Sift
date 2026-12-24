# Guardrails for private information

Every call to the AI model goes through one checkpoint, `GuardedLLM` in `backend/app/services/llm.py`. It replaces private details with labels before the text leaves the computer, and checks the answer the same way before it is saved or shown:

```
Asha Rao, Aadhaar 0000 1111 2222, PAN ABCPE1234F
Asha Rao, Aadhaar [AADHAAR], PAN [PAN]
```

If masking fails, nothing is sent. The backend prints how many details it masked, never the details themselves. Your files, the index and search are not changed.

**What is masked:** Aadhaar, Indian and Nepali PAN, passport and driving licence numbers, GSTIN, voter ID, Nepali citizenship and national ID numbers (also in Devanagari digits), phone numbers, email addresses, dates of birth, bank accounts, IFSC, cards, UPI IDs, passwords and API keys. [Microsoft Presidio](https://github.com/microsoft/presidio) does the matching, with extra rules for what it does not cover in `backend/app/services/guardrails.py`.

**What is never sent:** the text of files that are private as a whole. These are files marked confidential, identity documents such as an Aadhaar card, passport or citizenship certificate, short files with a person's ID number such as an enrolment receipt, and longer ones that also have a date of birth or a second kind of ID number. Search still finds them and they still open, but in place of a summary Sift shows "Kept private: not sent to AI". The rules are in `backend/app/services/confidential.py`. If a file cannot be checked, it is kept private.

**What is not masked:** names and postal addresses in other files, all file names, and confidential text that is not marked as such. Badly scanned or unlabelled numbers can be missed. `OCR_PROVIDER=huggingface` and `EMBEDDING_PROVIDER=openai` send file content to those services without passing this checkpoint; both are off by default.

**How it is measured.** `backend/eval/masking_texts.txt` holds 225 short invented texts with every private value marked. The rules were improved on the development part only.

| Part | Texts | Private values caught (recall) | Masked parts that were private (precision) |
| --- | --- | --- | --- |
| Development | 175 | 152 of 152 | 152 of 152 |
| Held-out | 50 | 45 of 45 | 45 of 45 |

The first held-out part scored 33 of 38. Its misses led to better rules, so it moved to the development part and new held-out texts were written. The texts are short and clean, so expect lower numbers on real documents. To score again, run this from `backend`:

```powershell
..\.venv\Scripts\python.exe -m eval.masking --details
```

The files that stay private are tested on 80 invented files, such as badly scanned ID cards and a guide to getting a passport. None of the 41 private files would be sent, and none of the 39 ordinary files are kept back. The files and the rules have the same author, so real files will be harder. To check again, run `python -m eval.confidential` the same way.

A separate test runs whole chats over files with private details and checks everything the AI model would receive.

## Accounts and stored data

Sift keeps the extracted text, chats and summaries in the PostgreSQL database set by `DATABASE_URL`. Accounts are separated by the backend, so this does not hide data from someone who can already read the database or this computer's disk.
