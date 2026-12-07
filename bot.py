import os

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.environ["DISCORD_TOKEN"]
STAFF_CHANNEL_ID = int(os.environ["STAFF_CHANNEL_ID"])
ANSWERS_CHANNEL_ID = int(os.environ["ANSWERS_CHANNEL_ID"])
STAFF_ROLE_ID = int(os.environ.get("STAFF_ROLE_ID", 0))

BLUE = discord.Color.blurple()
GREEN = discord.Color.green()


def is_staff(member: discord.Member) -> bool:
    if STAFF_ROLE_ID:
        return any(r.id == STAFF_ROLE_ID for r in member.roles) or member.guild_permissions.administrator
    return member.guild_permissions.manage_messages


def parse_question(embed: discord.Embed) -> tuple[int, str]:
    author_id = int(embed.footer.text.split(":", 1)[1])
    question = embed.description.split("**Question:**\n", 1)[1]
    return author_id, question


class AskModal(discord.ui.Modal, title="Submit a question"):
    question = discord.ui.TextInput(
        label="What's your question?",
        style=discord.TextStyle.paragraph,
        placeholder="Enter your question here...",
        min_length=5,
        max_length=3000,
        required=True,
    )

    async def on_submit(self, interaction: discord.Interaction):
        channel = interaction.client.get_channel(STAFF_CHANNEL_ID) or await interaction.client.fetch_channel(STAFF_CHANNEL_ID)
        embed = discord.Embed(
            title="New Question",
            description=f"**Author:**\n{interaction.user.mention}\n\n**Question:**\n{self.question.value}",
            color=BLUE,
        )
        embed.set_footer(text=f"author_id:{interaction.user.id}")
        await channel.send(embed=embed, view=AnswerView())
        await interaction.response.send_message("✅ Your question was sent to the staff. You'll get an answer in the answers channel.", ephemeral=True)


class AskView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Ask your question", style=discord.ButtonStyle.primary, custom_id="qa:ask")
    async def ask(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AskModal())


class AnswerModal(discord.ui.Modal, title="Answer the question"):
    answer = discord.ui.TextInput(
        label="Your answer",
        style=discord.TextStyle.paragraph,
        max_length=1500,
        required=True,
    )

    def __init__(self, staff_message: discord.Message):
        super().__init__()
        self.staff_message = staff_message

    async def on_submit(self, interaction: discord.Interaction):
        author_id, question = parse_question(self.staff_message.embeds[0])

        result = discord.Embed(
            title="Answer Provided",
            description=(
                f"**Author:**\n<@{author_id}>\n\n"
                f"**Question:**\n{question}\n\n"
                f"**Answered by:**\n{interaction.user.mention}\n\n"
                f"**Answer:**\n{self.answer.value}"
            ),
            color=GREEN,
        )
        channel = interaction.client.get_channel(ANSWERS_CHANNEL_ID) or await interaction.client.fetch_channel(ANSWERS_CHANNEL_ID)
        await channel.send(content=f"<@{author_id}>", embed=result)

        done = self.staff_message.embeds[0]
        done.color = GREEN
        done.title = f"Answered by {interaction.user.display_name}"
        await self.staff_message.edit(embed=done, view=None)

        try:
            user = await interaction.client.fetch_user(author_id)
            await user.send(embed=result)
        except discord.HTTPException:
            pass

        await interaction.response.send_message("✅ Answer published.", ephemeral=True)


class AnswerView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Answer", style=discord.ButtonStyle.success, custom_id="qa:answer")
    async def answer(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            return await interaction.response.send_message("Staff only.", ephemeral=True)
        await interaction.response.send_modal(AnswerModal(interaction.message))


class QABot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=discord.Intents.default())

    async def setup_hook(self):
        self.add_view(AskView())
        self.add_view(AnswerView())
        await self.tree.sync()


bot = QABot()


@bot.tree.command(name="setup_ask", description="Post the 'Ask your question' button in this channel")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def setup_ask(interaction: discord.Interaction):
    await interaction.channel.send("Ask your question:", view=AskView())
    await interaction.response.send_message("Done ✅", ephemeral=True)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} ({bot.user.id})")


bot.run(TOKEN)
