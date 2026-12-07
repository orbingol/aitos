Extraction
==========

You see how a resume file becomes the text that scoring uses, and which
reader runs. Job descriptions you paste in the web app are stored as you
typed them. The CLI extracts a job file the same way it extracts a resume.

Score one resume after the stack is up:

.. code-block:: bash

   docker compose run --rm cli analyze my_cv.docx job_desc.txt

The first lines name the reader:

::

   Resume extractor: tika
   Job description extractor: text

``my_cv.docx`` goes through Tika. ``job_desc.txt`` is plain text, so the reader is
``text`` even when Tika is enabled. The label is ``tika``, ``local``, or
``text``.

With Docker
-----------

The API container sets ``TIKA_ENABLE`` to true and ``TIKA_URL`` to
``http://tika:9998``. The Tika service is ``apache/tika:latest-full``. The
host does not publish port 9998. The API and the ``cli`` service talk to it.

An upload to ``/api/cv`` writes the original file, then extracts. The stored
resume is the extracted text. The UI page for that CV is where you correct
it. Analysis reads the saved text, not the file again.

``TIKA_ENABLE=false`` switches the API to the local readers. The API does not
fall back to them while Tika is enabled. If Tika is enabled and the
extraction fails, the upload fails. The CLI default is different: see below.

From source with uv and poe
---------------------------

``uv run poe up --prod`` uses that same Compose setting. To run that command
through the ``cli`` task:

.. code-block:: bash

   uv run poe cli analyze my_cv.docx job_desc.txt

A ``.env`` file, or the environment of ``aitos serve``, can set
``TIKA_ENABLE`` and ``TIKA_URL`` when you run the API outside Compose. See
:doc:`configuration`.

Readers
-------

Three modes exist. The API uses ``tika`` or ``local``. The CLI uses ``auto``
unless you pass ``--extractor``.

``tika``
   Send the file to Apache Tika. Plain text is still read locally.

``local``
   Read PDF with pypdf and DOCX with mammoth. Other types, including
   ``.doc``, are rejected. The message tells you to enable Tika or upload a
   PDF or DOCX.

``auto``
   Check Tika once, on the first file, and remember the answer for that
   process. Use Tika when it answers. Use the local readers when it does not.

The CLI flags are ``--extractor auto``, ``--extractor tika``,
``--extractor local``, and ``--poppler``. ``--poppler`` selects the local
reader.

Plain text is decoded as UTF-8. A file that is not valid UTF-8 is an error.
The text has to contain something other than whitespace. An empty result is
an error for every reader, and the web upload does not create a resume row.

Tika's reply is cleaned before it is stored: HTML is stripped and spacing is
normalized. pypdf and mammoth text is stored as those libraries return it,
after the empty check.

``TIKA_TIMEOUT_MS`` is how long one Tika call may take. The default is 10000
milliseconds.

The web UI
----------

**Manage CV / Resume** accepts ``.pdf``, ``.docx``, and ``.doc``. With Tika
running, ``.doc`` is sent to Tika. With ``TIKA_ENABLE=false``, ``.doc`` is
rejected and PDF and DOCX still work.

nginx allows request bodies up to 32 MB. A larger upload fails at the proxy.

The file on disk is a generated name plus the original suffix. The database
keeps the name you uploaded and the extracted text. Deleting the CV in the
UI removes the database row and its reports. It leaves the file on disk
until you remove the volume (:doc:`data-and-storage`).

**Manage JD** does not upload a file. The title and the text you type are
the job description.

The CLI
-------

``aitos analyze`` extracts the resume and the job file, prints both reader
names, and sends the text to the model. Supported names are ``.pdf``,
``.docx``, and ``.txt``. With ``auto``, a PDF or DOCX still works when Tika
is down, through pypdf or mammoth.

``aitos build`` extracts each example pair, the target job, and the optional
story file. It prints ``Extractor (<filename>): <reader>`` for each one.

.. note::

   The Tika image is the official Apache image. It includes Bouncy Castle
   cryptography (ECCN 5D002). See the
   `Apache Tika README <https://github.com/apache/tika/blob/main/README.md>`_.
   AiToS pulls that image and does not ship Tika.

.. seealso::

   The request path: :doc:`how-it-works`.
   ``TIKA_URL`` and ``TIKA_ENABLE``: :doc:`configuration`.
