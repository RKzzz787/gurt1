import discord
from discord.ext import commands, tasks
import random
import asyncio
import os
import json
import aiohttp
from datetime import datetime, timedelta

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix='/', intents=intents)

# Replace with your Discord User ID
YOUR_USER_ID = 713233640313585694  # Replace this with your actual Discord User ID

# File paths
CONFIG_FILE = 'bot_config.json'
POINTS_FILE = 'user_points.json'

# Store settings for each guild (server)
guild_settings = {}
# Store auto-react users for each guild
auto_react_users = {}
# Store user points
user_points = {}
# Store meme images paths
meme_images = []

# Create necessary folders
if not os.path.exists('memes'):
    os.makedirs('memes')

def load_config():
    """Load bot configuration from JSON file"""
    global guild_settings, auto_react_users
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                guild_settings = data.get('guild_settings', {})
                auto_react_users = data.get('auto_react_users', {})
                
                # Convert string keys back to integers and handle datetime
                new_guild_settings = {}
                for k, v in guild_settings.items():
                    guild_id = int(k)
                    new_guild_settings[guild_id] = v.copy()
                    
                    # Convert last_message_time string back to datetime if it exists
                    if 'last_message_time' in v and isinstance(v['last_message_time'], str):
                        try:
                            new_guild_settings[guild_id]['last_message_time'] = datetime.fromisoformat(v['last_message_time'])
                        except:
                            new_guild_settings[guild_id]['last_message_time'] = datetime.now()
                    elif 'last_message_time' not in v:
                        new_guild_settings[guild_id]['last_message_time'] = datetime.now()
                
                guild_settings = new_guild_settings
                auto_react_users = {int(k): {int(u): e for u, e in v.items()} for k, v in auto_react_users.items()}
                print("✅ Configuración cargada exitosamente")
        else:
            print("📝 Archivo de configuración no encontrado, creando uno nuevo")
            guild_settings = {}
            auto_react_users = {}
    except Exception as e:
        print(f"❌ Error cargando configuración: {e}")
        print("🔧 Usando configuración por defecto")
        guild_settings = {}
        auto_react_users = {}

def save_config():
    """Save bot configuration to JSON file"""
    try:
        # Convert datetime objects to strings for JSON serialization
        serializable_settings = {}
        for guild_id, settings in guild_settings.items():
            serializable_settings[guild_id] = settings.copy()
            if 'last_message_time' in settings:
                if isinstance(settings['last_message_time'], datetime):
                    serializable_settings[guild_id]['last_message_time'] = settings['last_message_time'].isoformat()
        
        data = {
            'guild_settings': serializable_settings,
            'auto_react_users': auto_react_users
        }
        
        # Create backup of existing config
        if os.path.exists(CONFIG_FILE):
            backup_file = f"{CONFIG_FILE}.backup"
            with open(CONFIG_FILE, 'r', encoding='utf-8') as original:
                with open(backup_file, 'w', encoding='utf-8') as backup:
                    backup.write(original.read())
            print(f"📋 Backup creado: {backup_file}")
        
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print("✅ Configuración guardada exitosamente")
    except Exception as e:
        print(f"❌ Error guardando configuración: {e}")

def load_points():
    """Load user points from JSON file"""
    global user_points
    try:
        if os.path.exists(POINTS_FILE):
            with open(POINTS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # Convert string keys back to integers
                user_points = {}
                for guild_id, users in data.items():
                    user_points[int(guild_id)] = {int(user_id): points for user_id, points in users.items()}
                print("Points loaded successfully")
    except Exception as e:
        print(f"Error loading points: {e}")

def save_points():
    """Save user points to JSON file"""
    try:
        with open(POINTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(user_points, f, indent=2)
        print("Points saved successfully")
    except Exception as e:
        print(f"Error saving points: {e}")

def load_meme_images():
    """Load all meme images from the memes folder"""
    global meme_images
    meme_images = []
    if os.path.exists('memes'):
        for file in os.listdir('memes'):
            if file.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                meme_images.append(os.path.join('memes', file))
    print(f"Loaded {len(meme_images)} meme images")

def add_points(guild_id, user_id, points=1):
    """Add points to a user"""
    if guild_id not in user_points:
        user_points[guild_id] = {}
    if user_id not in user_points[guild_id]:
        user_points[guild_id][user_id] = 0
    user_points[guild_id][user_id] += points
    save_points()
    return user_points[guild_id][user_id]

async def send_webhook_message(webhook_url, title, description, color=0x00ff00, image_url=None, user_avatar=None):
    """Send a message using webhook"""
    embed = {
        "title": title,
        "description": description,
        "color": color,
        "timestamp": datetime.now().astimezone().isoformat(),
        "footer": {
            "text": "🎯 Sistema de Contribuciones",
        }
    }
    
    if image_url:
        embed["image"] = {"url": image_url}
    
    # Add user avatar as thumbnail if provided
    if user_avatar:
        embed["thumbnail"] = {"url": user_avatar}
    
    payload = {
        "embeds": [embed]
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(webhook_url, json=payload) as response:
                if response.status in [200, 204]:
                    print(f"✅ Webhook enviado exitosamente (status: {response.status})")
                    return True
                else:
                    error_text = await response.text()
                    print(f"❌ Error del webhook {response.status}: {error_text}")
                    return False
    except Exception as e:
        print(f"❌ Error de conexión del webhook: {e}")
        return False

@bot.event
async def on_ready():
    print(f'Bot is ready! Logged in as {bot.user.name}')
    load_config()
    load_points()
    load_meme_images()
    check_activity.start()

# Points system commands
@bot.tree.command(name="setrewardrole", description="Set the role given when reaching 10 points")
@discord.app_commands.describe(role="The role to give when users reach 10 points")
async def set_reward_role(interaction: discord.Interaction, role: discord.Role):
    guild_id = interaction.guild.id
    if guild_id not in guild_settings:
        guild_settings[guild_id] = {}
        
    guild_settings[guild_id]['reward_role'] = role.id
    save_config()
    await interaction.response.send_message(f"Reward role set to {role.mention} for users reaching 10 points!")

@bot.tree.command(name="setcontributionchannel", description="Set the channel for contribution tracking")
@discord.app_commands.describe(
    channel="The channel where contributions will be tracked",
    webhook_url="The webhook URL for sending contribution messages"
)
async def set_contribution_channel(interaction: discord.Interaction, channel: discord.TextChannel, webhook_url: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("You need administrator permissions to use this command!", ephemeral=True)
        return
    
    guild_id = interaction.guild.id
    if guild_id not in guild_settings:
        guild_settings[guild_id] = {}
    
    guild_settings[guild_id]['contribution_channel'] = channel.id
    guild_settings[guild_id]['contribution_webhook'] = webhook_url
    save_config()
    await interaction.response.send_message(f"Contribution tracking set for {channel.mention} with webhook!")

@bot.tree.command(name="addpoints", description="Manually add points to a user")
@discord.app_commands.describe(
    user="The user to add points to",
    points="Number of points to add (default: 1)"
)
async def add_points_command(interaction: discord.Interaction, user: discord.Member, points: int = 1):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("You need administrator permissions to use this command!", ephemeral=True)
        return
    
    guild_id = interaction.guild.id
    total_points = add_points(guild_id, user.id, points)
    
    # Check if user reached 10 points and give role
    if guild_id in guild_settings and 'reward_role' in guild_settings[guild_id]:
        if total_points >= 10:
            role_id = guild_settings[guild_id]['reward_role']
            role = interaction.guild.get_role(role_id)
            if role and role not in user.roles:
                try:
                    await user.add_roles(role)
                    await interaction.response.send_message(f"Added {points} points to {user.mention}! They now have {total_points} points and received the {role.mention} role! 🎉")
                    return
                except discord.HTTPException:
                    pass
    
    await interaction.response.send_message(f"Added {points} points to {user.mention}! They now have {total_points} points.")

@bot.tree.command(name="checkpoints", description="Verificar puntos de un usuario")
@discord.app_commands.describe(user="El usuario para verificar puntos (opcional)")
async def check_points(interaction: discord.Interaction, user: discord.Member = None):
    # Anyone can check points - no permission check
    target_user = user or interaction.user
    guild_id = interaction.guild.id
    
    if guild_id not in user_points or target_user.id not in user_points[guild_id]:
        points = 0
    else:
        points = user_points[guild_id][target_user.id]
    
    embed = discord.Embed(
        title="📊 Puntos del Usuario",
        description=f"{target_user.mention} tiene **{points}** puntos",
        color=0x0099ff
    )
    embed.add_field(name="Progreso hacia Recompensa", value=f"{points}/10 puntos", inline=False)
    embed.set_thumbnail(url=target_user.display_avatar.url)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="leaderboard", description="Mostrar la tabla de clasificación de puntos")
async def leaderboard(interaction: discord.Interaction):
    # Anyone can see leaderboard - no permission check
    guild_id = interaction.guild.id
    
    if guild_id not in user_points or not user_points[guild_id]:
        await interaction.response.send_message("¡No hay datos de puntos disponibles para este servidor!")
        return
    
    # Sort users by points
    sorted_users = sorted(user_points[guild_id].items(), key=lambda x: x[1], reverse=True)[:10]
    
    embed = discord.Embed(title="🏆 Tabla de Clasificación de Puntos", color=0xffd700)
    
    leaderboard_text = ""
    for i, (user_id, points) in enumerate(sorted_users, 1):
        user = interaction.guild.get_member(user_id)
        if user:
            medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"**{i}.**"
            leaderboard_text += f"{medal} {user.display_name} - **{points}** puntos\n"
    
    if leaderboard_text:
        embed.description = leaderboard_text
    else:
        embed.description = "No se encontraron usuarios válidos"
    
    await interaction.response.send_message(embed=embed)

# Auto-react commands
@bot.tree.command(name="autoreact", description="Set a user to auto-react to their messages")
@discord.app_commands.describe(
    user="The user to auto-react to",
    emoji="The emoji to react with (default: 👍)"
)
async def autoreact(interaction: discord.Interaction, user: discord.Member, emoji: str = "👍"):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("You need administrator permissions to use this command!", ephemeral=True)
        return
    
    guild_id = interaction.guild.id
    if guild_id not in auto_react_users:
        auto_react_users[guild_id] = {}
    
    auto_react_users[guild_id][user.id] = emoji
    save_config()
    await interaction.response.send_message(f"Now auto-reacting to {user.mention}'s messages with {emoji}")

@bot.tree.command(name="removeautoreact", description="Remove auto-react for a user")
@discord.app_commands.describe(user="The user to remove auto-react from")
async def remove_autoreact(interaction: discord.Interaction, user: discord.Member):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("You need administrator permissions to use this command!", ephemeral=True)
        return
    
    guild_id = interaction.guild.id
    if guild_id in auto_react_users and user.id in auto_react_users[guild_id]:
        del auto_react_users[guild_id][user.id]
        save_config()
        await interaction.response.send_message(f"Removed auto-react for {user.mention}")
    else:
        await interaction.response.send_message(f"{user.mention} doesn't have auto-react enabled")

@bot.tree.command(name="listautoreact", description="List all users with auto-react enabled")
async def list_autoreact(interaction: discord.Interaction):
    guild_id = interaction.guild.id
    if guild_id not in auto_react_users or not auto_react_users[guild_id]:
        await interaction.response.send_message("No users have auto-react enabled")
        return
    
    users_list = []
    for user_id, emoji in auto_react_users[guild_id].items():
        user = interaction.guild.get_member(user_id)
        if user:
            users_list.append(f"{user.mention} - {emoji}")
    
    if users_list:
        embed = discord.Embed(title="Auto-React Users", description="\n".join(users_list), color=0x00ff00)
        await interaction.response.send_message(embed=embed)
    else:
        await interaction.response.send_message("No valid users found with auto-react enabled")

# Meme system commands
@bot.tree.command(name="addmeme", description="Add a meme image to the collection")
async def add_meme(interaction: discord.Interaction, image: discord.Attachment):
    if not image.content_type or not image.content_type.startswith('image/'):
        await interaction.response.send_message("Please upload a valid image file!", ephemeral=True)
        return
    
    await interaction.response.defer()
    
    # Save the image to memes folder
    filename = f"meme_{len(meme_images)+1}_{image.filename}"
    filepath = os.path.join('memes', filename)
    
    try:
        await image.save(filepath)
        meme_images.append(filepath)
        
        # Add points to the user who contributed
        guild_id = interaction.guild.id
        total_points = add_points(guild_id, interaction.user.id)
        
        # Check for role reward
        role_message = ""
        if guild_id in guild_settings and 'reward_role' in guild_settings[guild_id]:
            if total_points >= 10:
                role_id = guild_settings[guild_id]['reward_role']
                role = interaction.guild.get_role(role_id)
                if role and role not in interaction.user.roles:
                    try:
                        await interaction.user.add_roles(role)
                        role_message = f"\n🎉 ¡Has ganado el rol {role.mention} por alcanzar 10 puntos!"
                    except discord.HTTPException:
                        pass
        
        # Send webhook notification if configured
        if guild_id in guild_settings and 'contribution_webhook' in guild_settings[guild_id]:
            webhook_url = guild_settings[guild_id]['contribution_webhook']
            contribution_count = len(meme_images)
            
            title = f"🎭 Nueva Contribución de Meme #{contribution_count}"
            description = f"**Contribuidor:** {interaction.user.display_name}\n**Fecha:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n**Archivo:** {filename}\n**Puntos Totales:** {total_points}"
            
            try:
                # First, upload image to Discord to get CDN URL
                contrib_channel_id = guild_settings[guild_id].get('contribution_channel')
                if contrib_channel_id:
                    contrib_channel = interaction.guild.get_channel(contrib_channel_id)
                    if contrib_channel:
                        # Upload to Discord and get CDN URL
                        with open(filepath, 'rb') as f:
                            temp_file = discord.File(f, filename=filename)
                            temp_message = await contrib_channel.send("🔄 Procesando contribución...", file=temp_file)
                            
                            if temp_message.attachments:
                                image_url = temp_message.attachments[0].url
                                await temp_message.delete()  # Clean up
                                print(f"📸 URL de imagen obtenida: {image_url}")
                                
                                # Get user avatar URL
                                user_avatar = interaction.user.display_avatar.url
                                
                                # Send webhook WITH image
                                await send_webhook_message(
                                    webhook_url, 
                                    title, 
                                    description, 
                                    color=0x9932cc,  # Purple color
                                    image_url=image_url,
                                    user_avatar=user_avatar
                                )
                                print("✅ Webhook enviado con imagen")
                            else:
                                print("⚠️ No se encontró archivo adjunto, enviando sin imagen")
                                user_avatar = interaction.user.display_avatar.url
                                await send_webhook_message(webhook_url, title, description, user_avatar=user_avatar)
                    else:
                        print("⚠️ Canal de contribuciones no encontrado")
                        user_avatar = interaction.user.display_avatar.url
                        await send_webhook_message(webhook_url, title, description, user_avatar=user_avatar)
                else:
                    print("⚠️ Canal de contribuciones no configurado")
                    user_avatar = interaction.user.display_avatar.url
                    await send_webhook_message(webhook_url, title, description, user_avatar=user_avatar)
                    
            except Exception as e:
                print(f"❌ Error del webhook: {e}")
                # Don't fail the meme upload if webhook fails
        
        await interaction.followup.send(f"¡Imagen meme añadida exitosamente! Total de memes: {len(meme_images)}\n¡Ahora tienes {total_points} puntos!{role_message}")
        
    except Exception as e:
        await interaction.followup.send(f"Error saving meme: {e}")
        
@bot.tree.command(name="listmemes", description="Show how many memes are available")
async def list_memes(interaction: discord.Interaction):
    load_meme_images()  # Refresh the list
    await interaction.response.send_message(f"Currently have {len(meme_images)} meme images available")

# Ping system commands
@bot.tree.command(name="setinactive", description="Set the inactive time threshold in minutes")
@discord.app_commands.describe(minutes="Minutes of inactivity before pinging (minimum 1)")
async def set_inactive_time(interaction: discord.Interaction, minutes: int):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("You need administrator permissions to use this command!", ephemeral=True)
        return
    
    if minutes < 1:
        await interaction.response.send_message("Please set a time greater than 1 minute!", ephemeral=True)
        return
    
    guild_settings[interaction.guild.id] = {
        **guild_settings.get(interaction.guild.id, {}),
        'inactive_time': minutes,
        'last_message_time': datetime.now(),
        'enabled': True
    }
    save_config()
    await interaction.response.send_message(f"Inactive time threshold set to {minutes} minutes!")

@bot.tree.command(name="toggleping", description="Toggle the random ping feature")
async def toggle_ping(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("You need administrator permissions to use this command!", ephemeral=True)
        return
    
    guild_id = interaction.guild.id
    if guild_id not in guild_settings:
        guild_settings[guild_id] = {
            'inactive_time': 30,
            'last_message_time': datetime.now(),
            'enabled': True
        }
    else:
        guild_settings[guild_id]['enabled'] = not guild_settings[guild_id].get('enabled', True)
    
    save_config()
    status = "enabled" if guild_settings[guild_id]['enabled'] else "disabled"
    await interaction.response.send_message(f"Random ping feature is now {status}!")

@bot.tree.command(name="setpingchannel", description="Set the channel where inactive ping messages will be sent")
@discord.app_commands.describe(channel="The channel where ping messages will be sent")
async def set_ping_channel(interaction: discord.Interaction, channel: discord.TextChannel):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("You need administrator permissions to use this command!", ephemeral=True)
        return
    
    guild_id = interaction.guild.id
    if guild_id not in guild_settings:
        guild_settings[guild_id] = {}
    
    guild_settings[guild_id]['ping_channel'] = channel.id
    save_config()
    await interaction.response.send_message(f"Ping channel set to {channel.mention}!")

@bot.tree.command(name="pingstatus", description="Verificar la configuración actual del ping")
async def ping_status(interaction: discord.Interaction):
    # Anyone can check bot status - no permission check
    guild_id = interaction.guild.id
    if guild_id not in guild_settings:
        await interaction.response.send_message("¡La función de ping no está configurada para este servidor!", ephemeral=True)
        return
    
    settings = guild_settings[guild_id]
    status = "habilitado" if settings.get('enabled', False) else "deshabilitado"
    
    embed = discord.Embed(title="🤖 Estado del Bot", color=0x0099ff)
    embed.add_field(name="Sistema de Ping", value=status, inline=True)
    embed.add_field(name="Umbral de Inactividad", value=f"{settings.get('inactive_time', 30)} minutos", inline=True)
    embed.add_field(name="Usuarios con Auto-Reacción", value=len(auto_react_users.get(guild_id, {})), inline=True)
    embed.add_field(name="Memes Disponibles", value=len(meme_images), inline=True)
    
    # Ping channel info
    ping_channel_id = settings.get('ping_channel')
    if ping_channel_id:
        ping_channel = interaction.guild.get_channel(ping_channel_id)
        embed.add_field(name="Canal de Ping", value=ping_channel.mention if ping_channel else "Canal no encontrado", inline=True)
    else:
        embed.add_field(name="Canal de Ping", value="No configurado (usando primer canal)", inline=True)
    
    # Reward role info
    reward_role_id = settings.get('reward_role')
    if reward_role_id:
        role = interaction.guild.get_role(reward_role_id)
        embed.add_field(name="Rol de Recompensa", value=role.mention if role else "Rol no encontrado", inline=True)
    
    # Contribution channel info
    contrib_channel_id = settings.get('contribution_channel')
    if contrib_channel_id:
        channel = interaction.guild.get_channel(contrib_channel_id)
        embed.add_field(name="Canal de Contribuciones", value=channel.mention if channel else "Canal no encontrado", inline=True)
    
    await interaction.response.send_message(embed=embed)

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    
    guild_id = message.guild.id if message.guild else None
    
    # Update last message time
    if guild_id and guild_id in guild_settings:
        guild_settings[guild_id]['last_message_time'] = datetime.now()
    
    # Auto-react functionality
    if guild_id and guild_id in auto_react_users:
        if message.author.id in auto_react_users[guild_id]:
            emoji = auto_react_users[guild_id][message.author.id]
            try:
                await message.add_reaction(emoji)
            except discord.HTTPException:
                try:
                    await message.add_reaction("👍")
                except discord.HTTPException:
                    pass
    
    # Add points for regular messages (not commands)
    if guild_id and not message.content.startswith('/'):
        total_points = add_points(guild_id, message.author.id)
        
        # Check if user reached 10 points and give role
        if guild_id in guild_settings and 'reward_role' in guild_settings[guild_id]:
            if total_points == 10:  # Only trigger when they exactly reach 10
                role_id = guild_settings[guild_id]['reward_role']
                role = message.guild.get_role(role_id)
                if role and role not in message.author.roles:
                    try:
                        await message.author.add_roles(role)
                        await message.channel.send(f"🎉 ¡Felicidades {message.author.mention}! ¡Has ganado el rol {role.mention} por alcanzar 10 puntos!")
                    except discord.HTTPException:
                        pass
    
    await bot.process_commands(message)

@tasks.loop(minutes=1)
async def check_activity():
    for guild_id, settings in guild_settings.items():
        if not settings.get('enabled', False):
            continue
            
        guild = bot.get_guild(guild_id)
        if not guild:
            continue
            
        last_message = settings.get('last_message_time')
        if not last_message:
            continue
            
        inactive_minutes = settings.get('inactive_time', 30)
        
        if datetime.now() - last_message >= timedelta(minutes=inactive_minutes):
            # Usar el canal configurado o el primer canal disponible como fallback
            ping_channel_id = settings.get('ping_channel')
            if ping_channel_id:
                channel = guild.get_channel(ping_channel_id)
                if not channel:  # Si el canal configurado no existe, usar el primero
                    channel = guild.text_channels[0] if guild.text_channels else None
            else:
                channel = guild.text_channels[0] if guild.text_channels else None
            
            if not channel:
                print(f"❌ No se pudo encontrar canal para enviar ping en guild {guild_id}")
                continue
            
            # Get random members and roles
            members = [member for member in guild.members if not member.bot]  # Exclude bots
            roles = [role for role in guild.roles if role.mentionable and not role.is_default()]
            
            if not members:
                continue
                
            selected_members = random.sample(members, min(5, len(members)))
            selected_role = random.choice(roles) if roles else None
            
            # Create mention message
            mentions = " ".join(member.mention for member in selected_members)
            role_mention = f"{selected_role.mention} " if selected_role else ""
            
            message_content = f"{role_mention}{mentions} no han hablado por {inactive_minutes} minutos huevones"
            
            # Send message with or without meme
            if meme_images:
                random_meme = random.choice(meme_images)
                try:
                    with open(random_meme, 'rb') as f:
                        file = discord.File(f, filename=os.path.basename(random_meme))
                        await channel.send(content=message_content, file=file)
                    print(f"✅ Mensaje de ping enviado en {channel.name} con meme")
                except Exception as e:
                    await channel.send(message_content)
                    print(f"❌ Error enviando meme, enviado solo texto: {e}")
            else:
                await channel.send(message_content)
                print(f"✅ Mensaje de ping enviado en {channel.name} (sin memes disponibles)")
            
            settings['last_message_time'] = datetime.now()
# Debug and sync commands
@bot.tree.command(name="debug", description="Show all registered commands")
async def debug_commands(interaction: discord.Interaction):
    if interaction.user.id != YOUR_USER_ID:
        await interaction.response.send_message("Only the bot owner can use this command!", ephemeral=True)
        return
    
    commands = [f"`{cmd.name}` - {cmd.description}" for cmd in bot.tree.get_commands()]
    if commands:
        embed = discord.Embed(title="🔍 Registered Commands", color=0xff9900)
        embed.description = "\n".join(commands)
        await interaction.response.send_message(embed=embed, ephemeral=True)
    else:
        await interaction.response.send_message("No commands registered!", ephemeral=True)

# Force clear and resync
@bot.tree.command(name="forcesync", description="Force clear and re-sync all commands")
async def force_sync(interaction: discord.Interaction):
    if interaction.user.id != YOUR_USER_ID:
        await interaction.response.send_message("Only the bot owner can use this command!", ephemeral=True)
        return
    
    try:
        # Clear existing commands
        bot.tree.clear_commands(guild=None)
        print("Cleared all commands")
        
        # Sync new commands
        synced = await bot.tree.sync()
        print(f"Force synced {len(synced)} command(s)")
        
        await interaction.response.send_message(f"✅ Force synced {len(synced)} command(s)!", ephemeral=True)
    except Exception as e:
        print(f"Error in force sync: {e}")
        await interaction.response.send_message(f"❌ Error: {e}", ephemeral=True)

# Repair JSON command
@bot.tree.command(name="repairjson", description="Repair corrupted JSON configuration files")
async def repair_json(interaction: discord.Interaction):
    if interaction.user.id != YOUR_USER_ID:
        await interaction.response.send_message("Only the bot owner can use this command!", ephemeral=True)
        return
    
    try:
        # Try to fix the bot_config.json
        fixed_config = {
            "guild_settings": {},
            "auto_react_users": {}
        }
        
        # If there's an existing config, try to salvage what we can
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
                    if 'guild_settings' in existing_data:
                        fixed_config['guild_settings'] = existing_data['guild_settings']
                    if 'auto_react_users' in existing_data:
                        fixed_config['auto_react_users'] = existing_data['auto_react_users']
            except:
                pass
        
        # Create backup and save fixed config
        if os.path.exists(CONFIG_FILE):
            backup_name = f"{CONFIG_FILE}.corrupted.backup"
            os.rename(CONFIG_FILE, backup_name)
            
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(fixed_config, f, indent=2, ensure_ascii=False)
        
        # Reload config
        load_config()
        
        await interaction.response.send_message("✅ JSON configuration repaired successfully!", ephemeral=True)
        print("🔧 JSON configuration repaired")
        
    except Exception as e:
        await interaction.response.send_message(f"❌ Error repairing JSON: {e}", ephemeral=True)
        print(f"❌ Error repairing JSON: {e}")

# Regular sync command  
@bot.tree.command(name="sync", description="Manually sync slash commands")
async def sync_commands(interaction: discord.Interaction):
    if interaction.user.id != YOUR_USER_ID:
        await interaction.response.send_message("Only the bot owner can use this command!", ephemeral=True)
        return
    
    try:
        synced = await bot.tree.sync()
        await interaction.response.send_message(f"✅ Successfully synced {len(synced)} command(s)!", ephemeral=True)
        print(f"Manual sync: {len(synced)} commands")
    except Exception as e:
        print(f"Manual sync error: {e}")
        await interaction.response.send_message(f"❌ Failed to sync: {e}", ephemeral=True)

# Enhanced startup sync
@bot.event
async def on_ready():
    print(f'🤖 Bot is ready! Logged in as {bot.user.name}')
    load_config()
    load_points()
    load_meme_images()
    
    # Force sync on startup
    try:
        print("🔄 Syncing slash commands...")
        synced = await bot.tree.sync()
        print(f"✅ Synced {len(synced)} slash commands successfully!")
        
        # Print all command names for debugging
        command_names = [cmd.name for cmd in bot.tree.get_commands()]
        print(f"📋 Available commands: {', '.join(command_names)}")
        
    except Exception as e:
        print(f"❌ Failed to sync commands: {e}")
    
    check_activity.start()

# Replace 'YOUR_BOT_TOKEN' with your actual bot token
bot.run('MTQxMDA1OTMyOTc1NDc2MzQ0Ng.GNXCNP.WPHA-g8Dvdm40hcdd0QEKAR4i9-mLpy5GDTvjE')