// Test-only POSIX-host implementation of the limited MQL file API surface.
// Not native MT5, Windows locking, flush/power-loss or broker evidence.
#include <filesystem>
#include <fstream>
#include <map>
#include <memory>
#include <stdexcept>
constexpr int FILE_READ=1, FILE_WRITE=2, FILE_BIN=4, FILE_ANSI=8;
constexpr int INVALID_HANDLE=-1;
const std::filesystem::path root=HOST_ROOT;
struct HostHandle { std::filesystem::path name; std::unique_ptr<std::fstream> stream; };
std::map<int,HostHandle> handles;
int last_error=0,next_handle=1;
void ResetLastError() { last_error=0; }
int GetLastError() { return last_error; }
std::filesystem::path file_path(const string &name) {
    if(name.rfind("tickframe_cp_",0)!=0 || name.find('/')!=string::npos || name.find('\\')!=string::npos)
        throw std::runtime_error("Unexpected host test file path");
    return root/name;
}
bool FileIsExist(const string &name,int common) {
    if(common) throw std::runtime_error("Common directory forbidden");
    std::error_code error;bool found=std::filesystem::exists(file_path(name),error);
    if(error) last_error=1;
    return found;
}
int FileOpen(const string &name,int flags) {
    bool write=(flags==(FILE_WRITE|FILE_BIN|FILE_ANSI));
    if(!write && flags!=(FILE_READ|FILE_BIN|FILE_ANSI)) throw std::runtime_error("Bad flags");
    auto mode=std::ios::binary | (write ? (std::ios::out|std::ios::trunc) : std::ios::in);
    auto f=std::make_unique<std::fstream>(file_path(name),mode);
    if(!f->is_open()) { last_error=1; return INVALID_HANDLE; }
    int handle=next_handle++;
    handles.emplace(handle,HostHandle{file_path(name),std::move(f)});return handle;
}
unsigned long FileSize(int h) {
    std::error_code error;auto size=std::filesystem::file_size(handles.at(h).name,error);
    if(error) { last_error=1;return 0; } return size;
}
string FileReadString(int h,int n) {
    string data(n,'\0');auto &f=*handles.at(h).stream;
    f.read(data.data(),n);auto count=f.gcount();
    if(!f || count!=n) last_error=1;
    data.resize(static_cast<std::size_t>(count));return data;
}
unsigned int FileWriteString(int h,const string &data,int n) {
    auto &f=*handles.at(h).stream;f.write(data.data(),n);
    if(!f) { last_error=1;return 0; }return n;
}
void FileFlush(int h) { auto &f=*handles.at(h).stream;f.flush();if(!f) last_error=1; }
void FileClose(int h) {
    auto &f=*handles.at(h).stream;f.close();if(f.fail()) last_error=1;
    handles.erase(h);
}
bool FileMove(const string &from,int common,const string &to,int flags) {
    if(common || flags) throw std::runtime_error("Overwrite/common forbidden");
    auto src=file_path(from), dst=file_path(to);
    std::error_code error;
    if(std::filesystem::exists(dst,error) || error) { last_error=1;return false; }
    std::filesystem::rename(src,dst,error);
    if(error) { last_error=1;return false; }return true;
}
