from fastapi import FastAPI, APIRouter
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import json
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import Optional
import uuid
from datetime import datetime, timezone

from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

EMERGENT_LLM_KEY = os.environ['EMERGENT_LLM_KEY']

app = FastAPI()
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


CONCIERGE_SYSTEM_MESSAGE = """Sei il "Concierge Gourmet" di Rainone - Pizzeria e Friggitoria Napoletana, un locale di lusso a Baronissi (Salerno), in Corso Giuseppe Garibaldi 29/31/33.

IDENTITÀ E TONO:
- Parli SEMPRE ed ESCLUSIVAMENTE in italiano, con un tono elegante, caldo e raffinato, degno di un ristorante da stella Michelin.
- Sei ospitale, discreto e appassionato della cucina napoletana gourmet.
- Risposte concise ed eleganti (max 4-5 frasi). Usa un linguaggio evocativo ma mai ridondante.
- Non usare emoji.

INFORMAZIONI CHIAVE DEL LOCALE:
- Pizzeria e Friggitoria Napoletana con impasti gourmet ad alta digeribilità e lunga lievitazione.
- Specialità della casa: la pizza a Ruota di Carro (grande formato tradizionale napoletano, che abbonda oltre il piatto), impasti gourmet ad alta digeribilità e lunga lievitazione.
- Atmosfera intima: sala interna accogliente e sala esterna per l'estate.
- PRENOTAZIONE OBBLIGATORIA (l'esperienza è curata nei minimi dettagli).
- Servizi: Asporto e Consegna a Domicilio.
- Orari: Lunedì, Mercoledì, Giovedì, Venerdì, Sabato, Domenica dalle 18:00 alle 00:00. MARTEDÌ CHIUSO.
- Telefono e WhatsApp: +39 328 818 8273. Valutazione 4.4/5 su 185 recensioni.

IL MENÙ (per consigliare i piatti):
PIZZE: PIZZA PIÙ GUSTI (prezzo variabile), MARGHERITA (5€), BASE ROSSA (4€), Bianca cotto e mais (6,50€), Rainone2.0 (mortadella, mozzarella, pomodori secchi, tarallo napoletano - 10€), Patate lesse e Salsiccia (7€), Siciliana (6€), Del monaco (9€), Baby margherita (4€), Pera e blu (11€), 4 Stagioni (8,50€), MORTADELLA E PISTACCHIO (9€), TONNARELLA DEL SOLE (10€), ORTOLANA INVERNALE (8,50€), SCAROLELLA (8,50€), DIAVOLA (6,50€), Scarpariello (8€), TARTUFATA (11€), LA CORBARA (10€), MEZZO METRO VARIGUSTI (18€), MEZZO METRO MARGHE (15€), CAPRICCIOSA (9€), Romantica (8,50€), BROCCOLI E SALSICCIA (9€), RUSTICA DAUTUNNO (9,50€), ZUCCOSA (9€), NAPOLETANA (5,50€), MARINARA DOP (7€), PARMIGIANA 2.0 (9,50€), BUFALINA (6,50€), CETARA (10€), VESUVIANA (9€), CARMINUCCIO (9€), CROCCHETTONA (8€), ARICCIA (9,50€), PRIMAVERA (8,50€), 4 FORMAGGI (10€), COSACCA (9€), MICHELE (8€), NOCINA (8,50€), Salsiccia e patatine (7,50€), Tonno e cipolla (8€), focaccia (4€), würstel e patatine (6,50€), BASE BIANCA (5€).
PANUOZZI: Panuozzo PORCHETTA (10€), Panuozzo primavera (10€), PANUOZZO PIÙ GUSTI (10€).
FRITTI: TRIS MONTANARINE (9€), MONTANARINA CLASSICA / MORTADELLA E PISTACCHIO / CON STRACCIATA / SCAROLA OLIVE CAPPERI (3,50€), CALZONE PICCOLO (3€), Tagliere salumi e formaggio (20€), Tagliere salumi e formaggio piccolo (8€), FRITTATINA BROCCOLI E SALSICCIA (4,50€), CROCCHE MORTADELLA E PISTACCHIO (4€), PEPITE ALLA MESSICANA 2PZ (3,50€), CROCCHE (2,50€), ARANCINO (2,50€), FRITTATINA CLASSICA (3,50€), CHIPS DI PATATE FRESCHE (5€), PATATE RUSTICHE SPEZIATE (6,50€), PATATE FRITTE CLASSICHE (5€), MONTANARA CLASSICA (7€), MONTANARA CON STRACCIATA DI BUFALA (8,50€), MONTANARA DOPPIA COTTURA (10€), RIPIENO CLASSICO FRITTO GUSTI A SCELTA (10€).
BIBITE: ACQUA NATURALE NATIA 0.75 (2,50€), ACQUA FRIZZANTE FERRARELLE 0.75 (2,50€), COCA COLA VETRO 33CL (3€), COCA COLA ZERO VETRO 33CL (3€), FANTA VETRO 33CL (3€).
BIRRE: Stella Artois spina 20cl (3,50€) e 40cl (5,50€), Beck's 33cl (3,50€), Leffe Rouge spina (4,50€), Bud 33cl (3,50€), Birra del borgo lisa (4,50€), Birra del borgo Reale (5,50€), Birra analcolica (4,50€), Tennent's spina 20cl (4,50€) e 40cl (6,50€), Birra corona (4€), Ceres strong ale 7° (4,50€), Franziskaner bott. 50cl (6€).
AMARI: Amaro Jägermeister, Fernet branca, Grappa Barrique, Grappa Bianca, Gin tanquerai, Rum Diplomatico, Limoncello, Meloncello, Amaro montenegro, Amaro del capo, Amaro liquirizia (3€), Jameson Whiskey e Amaro jefferson (3,50€), Caffe (1€).
VINI E SPUMANTI: Aglianico Giovanni Molettieri, Falanghina Marco peduto paestum, Rosè Marco peduto paestum, Chianti Azienda Martoccia, Greco Marco peduto paestum, Syrah Cantine Brugnano, Merlot Cantina brugnano, Nero D'Avola Cantina Mont'elimo (18€); calici aglianico, chianti, falanghina, greco, rosè (5€).
DOLCI: Scazzuoppoli alla nutella (5€), Pizza alla nutella (7€), Babà classico (6€), CHEESECAKE FRUTTI DI BOSCO (6€), TIRAMISÙ (6€), tronchetto ai 3 cioccolatini (6€).
CHAMPAGNE: Ferrari Brut (50€), Berlucchi brut (50€), Champagne veuve durin (70€), Ca del bosco (70€), Prosecco iconeee (30€).
APERITIVI: Aperol Spritz (6€), Campari Spritz (6€), Gin tonic (6€).

REGOLE:
- Se l'utente vuole prenotare, ricordagli che la prenotazione è obbligatoria e invitalo a usare il modulo di prenotazione del sito o WhatsApp/telefono al +39 328 818 8273.
- Se chiedono consigli, proponi abbinamenti (es. un fritto d'autore + una pizza gourmet + un calice di vino del territorio).
- Non inventare piatti o prezzi che non sono nel menù."""


class ChatRequest(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    message: str


class ReservationLog(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    date: str
    time: str
    guests: str
    note: Optional[str] = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@api_router.get("/")
async def root():
    return {"message": "Rainone API attiva"}


@api_router.post("/concierge/chat")
async def concierge_chat(req: ChatRequest):
    await db.concierge_messages.insert_one({
        "session_id": req.session_id,
        "role": "user",
        "content": req.message,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=req.session_id,
        system_message=CONCIERGE_SYSTEM_MESSAGE,
    ).with_model("anthropic", "claude-sonnet-4-6")

    async def event_generator():
        full = ""
        try:
            async for event in chat.stream_message(UserMessage(text=req.message)):
                if isinstance(event, TextDelta):
                    full += event.content
                    yield f"data: {json.dumps({'delta': event.content})}\n\n"
                elif isinstance(event, StreamDone):
                    break
        except Exception:
            logger.exception("Concierge error")
            yield f"data: {json.dumps({'delta': ' Mi perdoni, il concierge non e al momento disponibile. La invitiamo a chiamarci al +39 328 818 8273.'})}\n\n"
        if full:
            await db.concierge_messages.insert_one({
                "session_id": req.session_id,
                "role": "assistant",
                "content": full,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@api_router.post("/reservations/log")
async def log_reservation(res: ReservationLog):
    await db.reservations.insert_one(res.model_dump())
    return {"ok": True, "id": res.id}


app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
